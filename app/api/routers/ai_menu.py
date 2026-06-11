"""
app/api/routers/ai_menu.py
POST /api/ai/menu-recommendations
"""
import logging
from fastapi import APIRouter, HTTPException

from app.ai.schemas.recommendation_schema import (
    MenuRecommendationRequest,
    MenuRecommendationResponse,
    RecommendedItem,
)
from app.ai.services import gemini_service
from app.api.routers import register

logger = logging.getLogger(__name__)
router = register(APIRouter(prefix="/ai", tags=["AI - Recomendaciones de Menú"]))


@router.post(
    "/menu-recommendations",
    response_model=MenuRecommendationResponse,
    summary="Recomendaciones de menú con productos reales del DB",
)
async def menu_recommendations(request: MenuRecommendationRequest):
    logger.info(
        f"[ai_menu] ordered={len(request.ordered_items)} items | available={len(request.available_products)} products"
    )

    if not request.ordered_items:
        raise HTTPException(status_code=422, detail="ordered_items no puede estar vacío.")
    if not request.available_products:
        raise HTTPException(status_code=422, detail="available_products no puede estar vacío.")

    try:
        ordered_dicts = [i.model_dump() for i in request.ordered_items]
        available_dicts = [p.model_dump() for p in request.available_products]

        recommendations_raw, pitch = await gemini_service.recommend_menu_items(
            ordered_items=ordered_dicts,
            available_products=available_dicts,
            table_context=request.table_context,
        )

        recs: list[RecommendedItem] = []
        for r in recommendations_raw:
            if isinstance(r, dict):
                recs.append(RecommendedItem(
                    nombre=r.get("nombre", ""),
                    precio=float(r.get("precio", 0)),
                    razon=r.get("razon", ""),
                ))
            elif isinstance(r, str):
                recs.append(RecommendedItem(nombre=r, precio=0, razon=""))

        return MenuRecommendationResponse(recommendations=recs, pitch=pitch)
    except RuntimeError as e:
        logger.error(f"[ai_menu] Gemini error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(f"[ai_menu] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
