"""
routers/waste_ai.py — v2
POST /api/ai/waste-alerts
Analiza inventario próximo a vencer y genera recetas/especiales del día.
"""
import logging
from fastapi import APIRouter, HTTPException
from app.schemas.waste_schema import (
    WasteAlertRequest,
    WasteAlertResponse,
    DailySpecial,
)
from app.services import gemini_service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/ai", tags=["Gestión de Desperdicios"])


@router.post(
    "/waste-alerts",
    response_model=WasteAlertResponse,
    summary="Alertas de desperdicio con recetas del día",
    description=(
        "Analiza ingredientes próximos a caducar del inventario real, "
        "genera alertas, promociones y hasta 10 recetas de especiales del día/semana."
    ),
)
async def waste_alerts(request: WasteAlertRequest):
    logger.info(
        f"[waste_ai] waste-alerts | expiring={len(request.expiring_items)} items "
        f"| inventory={len(request.all_inventory)} total items"
    )

    if not request.expiring_items:
        raise HTTPException(status_code=422, detail="expiring_items no puede estar vacío.")

    try:
        expiring_dicts = [i.model_dump() for i in request.expiring_items]
        inventory_dicts = [i.model_dump() for i in request.all_inventory]

        result = await gemini_service.detect_waste_risk(
            expiring_items=expiring_dicts,
            all_inventory=inventory_dicts,
            business_type=request.business_type,
            restaurant_cuisine=request.restaurant_cuisine,
            exclude_names=request.exclude_names,
        )

        # Normalizar daily_specials
        specials: list[DailySpecial] = []
        for s in result.get("daily_specials", []):
            if isinstance(s, dict):
                specials.append(DailySpecial(
                    nombre=s.get("nombre", ""),
                    descripcion=s.get("descripcion", ""),
                    ingredientes_clave=s.get("ingredientes_clave", []),
                    precio_sugerido=s.get("precio_sugerido"),
                ))

        return WasteAlertResponse(
            alert=result.get("alert", ""),
            urgency=result.get("urgency", "media"),
            promotions=result.get("promotions", []),
            daily_specials=specials,
            tip=result.get("tip"),
        )
    except RuntimeError as e:
        logger.error(f"[waste_ai] Gemini error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(f"[waste_ai] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
