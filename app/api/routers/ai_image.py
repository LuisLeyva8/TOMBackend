"""
app/api/routers/ai_image.py
POST /api/ai/enhance-image
"""
import base64
import logging

from fastapi import APIRouter, File, Form, UploadFile
from google import genai
from google.genai import types
from pydantic import BaseModel

from app.api.routers import register
from app.core.config import get_settings

logger = logging.getLogger(__name__)
router = register(APIRouter(prefix="/ai", tags=["AI - Generación de Imágenes"]))

_client: genai.Client | None = None


def _get_client() -> genai.Client:
    global _client
    if _client is None:
        _client = genai.Client(api_key=get_settings().gemini_api_key)
    return _client


class EnhanceResponse(BaseModel):
    image_base64: str | None = None
    enhanced_url: str | None = None
    error: bool = False
    message: str | None = None


@router.post("/enhance-image", response_model=EnhanceResponse)
async def enhance_image(
    image: UploadFile = File(None),
    prompt: str = Form(...),
):
    logger.info(f"[ai_image] Solicitud de generación. Prompt: {prompt[:80]}...")

    if not prompt.strip():
        return EnhanceResponse(error=True, message="El prompt no puede estar vacío.")

    full_prompt = (
        f"Genera una imagen promocional para un restaurante. {prompt.strip()}. "
        "Estilo fotografía gastronómica profesional, alta calidad, colores vibrantes, "
        "imagen cuadrada sin márgenes."
    )

    try:
        response = _get_client().models.generate_content(
            model=get_settings().image_gen_model,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"]
            ),
        )

        image_bytes = None
        for part in response.candidates[0].content.parts:
            if part.inline_data is not None:
                image_bytes = part.inline_data.data
                break

        if not image_bytes:
            return EnhanceResponse(
                error=True,
                message="La IA no generó una imagen para ese prompt. Intenta con una descripción más detallada."
            )

        img_base64 = base64.b64encode(image_bytes).decode("utf-8")
        logger.info("[ai_image] Imagen generada exitosamente.")
        return EnhanceResponse(image_base64=img_base64, error=False, message="Imagen generada exitosamente con IA.")

    except Exception as e:
        error_str = str(e)
        logger.error(f"[ai_image] Error: {error_str}")

        if "PERMISSION_DENIED" in error_str or "403" in error_str:
            return EnhanceResponse(error=True, message="API key sin permiso para generación de imágenes.")
        if "quota" in error_str.lower() or "429" in error_str:
            return EnhanceResponse(error=True, message="Se superó la cuota de la API. Intenta en unos minutos.")
        if "404" in error_str or "NOT_FOUND" in error_str:
            return EnhanceResponse(error=True, message="Modelo de generación de imágenes no disponible con esta API key.")

        return EnhanceResponse(error=True, message=f"Error al generar imagen: {error_str}")
