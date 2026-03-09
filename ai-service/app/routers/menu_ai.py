"""
routers/menu_ai.py — v2
POST /api/ai/menu-recommendations
Genera pitch de upsell con base en lo ordenado y los productos disponibles del DB.
"""
import logging
from fastapi import APIRouter, HTTPException
from app.schemas.recommendation_schema import (
    MenuRecommendationRequest,
    MenuRecommendationResponse,
    RecommendedItem,
)
from app.services import gemini_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ai", tags=["Recomendaciones de Menú"])


@router.post(
    "/menu-recommendations",
    response_model=MenuRecommendationResponse,
    summary="Recomendaciones de menú con productos reales del DB",
    description=(
        "Recibe los productos que el cliente ya pidió y el catálogo completo disponible del negocio. "
        "Debe generar entre 2 y 4 recomendaciones adicionales que complementen el pedido actual."
        
        "Las recomendaciones deben tener coherencia gastronómica y lógica de consumo. "
        "El objetivo es mejorar la experiencia del cliente y aumentar el valor del pedido "
        "sin sugerir combinaciones extrañas, poco comunes o potencialmente incómodas."
        
        "Reglas generales:"
        "- Analiza el tipo de productos que el cliente ya pidió (comida, bebida, postre, snack, etc.)."
        "- Recomienda productos que normalmente se consumen junto con esos tipos de productos."
        "- Prioriza bebidas o acompañamientos cuando el cliente pidió comida."
        "- Si el cliente pidió bebidas alcohólicas, puedes sugerir snacks o alimentos que normalmente se consumen con ellas."
        "- Si el cliente pidió postres, prioriza bebidas calientes o ligeras que complementen el sabor."
        "- Evita combinaciones poco comunes o excesivamente pesadas (por ejemplo: postres muy dulces con bebidas muy azucaradas)."
        "- Nunca recomiendes productos que el cliente ya haya pedido."
        "- Solo utiliza productos que existan en el catálogo disponible."
        
        "Las recomendaciones deben sentirse naturales para cualquier tipo de negocio gastronómico."
        
        "Cada recomendación debe incluir:"
        "1. Nombre del producto."
        "2. Breve explicación de por qué combina bien con el pedido actual."
        "3. Un pitch corto que el mesero pueda decir directamente al cliente."
    ),
)
async def menu_recommendations(request: MenuRecommendationRequest):
    logger.info(
        f"[menu_ai] menu-recommendations | ordered={len(request.ordered_items)} items "
        f"| available={len(request.available_products)} products"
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

        # Normalizar recomendaciones al schema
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
        logger.error(f"[menu_ai] Gemini error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(f"[menu_ai] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
