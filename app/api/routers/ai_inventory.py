"""
app/api/routers/ai_inventory.py
POST /api/ai/predict-inventory
"""
import logging
from datetime import datetime, timezone
from fastapi import APIRouter, HTTPException

from app.ai.schemas.inventory_schema import InventoryPredictionRequest, InventoryPredictionResponse
from app.ai.services import gemini_service
from app.api.routers import register

logger = logging.getLogger(__name__)
router = register(APIRouter(prefix="/ai", tags=["AI - Inventario Predictivo"]))


@router.post(
    "/predict-inventory",
    response_model=InventoryPredictionResponse,
    summary="Predicción de inventario con eventos locales (Google Search)",
)
async def predict_inventory(request: InventoryPredictionRequest):
    logger.info(
        f"[ai_inventory] business={request.business_name} | type={request.business_type} | location={request.location}"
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
        logger.error(f"[ai_inventory] Gemini error: {e}")
        raise HTTPException(status_code=503, detail=str(e))
    except Exception as e:
        logger.exception(f"[ai_inventory] Unexpected error: {e}")
        raise HTTPException(status_code=500, detail="Error interno del servidor.")
