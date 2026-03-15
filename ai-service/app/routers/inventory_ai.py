"""
routers/inventory_ai.py — v2
POST /api/ai/predict-inventory
Busca eventos con Google Search y genera predicción de inventario personalizada.
"""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException
from app.schemas.inventory_schema import (
    InventoryPredictionRequest,
    InventoryPredictionResponse,
)
from app.services import gemini_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ai", tags=["Inventario Predictivo"])


@router.post(
    "/predict-inventory",
    response_model=InventoryPredictionResponse,
    summary="Predicción de inventario con eventos locales (Google Search)",
    description=(
        "Busca eventos locales en tiempo real con Google Search y genera "
        "recomendaciones de compra personalizadas al tipo de negocio."
    ),
)
async def predict_inventory(request: InventoryPredictionRequest):
    logger.info(
        f"[inventory_ai] predict-inventory | business={request.business_name} "
        f"| type={request.business_type} | location={request.location}"
    )

    try:
        inventory_dicts = [i.model_dump() for i in request.current_inventory]
        prediction = await gemini_service.analyze_sales_trends(
            business_type=request.business_type,
            business_name=request.business_name,
            location=request.location,
            current_inventory=inventory_dicts,
            custom_theme=request.custom_theme,
        )
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        return InventoryPredictionResponse(prediction=prediction, cached_at=today)
    except RuntimeError as e:
        logger.error(f"[inventory_ai] Gemini error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(f"[inventory_ai] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
