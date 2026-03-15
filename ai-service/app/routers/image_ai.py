"""
routers/image_ai.py
Endpoint para generación de imágenes con IA usando Gemini 2.0 Flash Image Generation.
Disponible con API key gratuita de Google AI Studio.
"""
import base64
import io
import logging

from fastapi import APIRouter, File, Form, UploadFile
from pydantic import BaseModel

from google import genai
from google.genai import types

from app.config import settings

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/ai",
    tags=["Image Enhancement AI"]
)

# Inicializar cliente del SDK nuevo (google-genai)
_client = genai.Client(api_key=settings.GEMINI_API_KEY)


class EnhanceResponse(BaseModel):
    image_base64: str | None = None
    enhanced_url: str | None = None
    error: bool = False
    message: str | None = None


@router.post("/enhance-image", response_model=EnhanceResponse)
async def enhance_image(
    image: UploadFile = File(None),
    prompt: str = Form(...)
):
    """
    Genera una imagen promocional con Gemini 2.0 Flash Image Generation.
    Devuelve la imagen generada en formato base64.
    """
    logger.info(f"Solicitud de generación de imagen. Prompt: {prompt[:80]}...")

    if not prompt.strip():
        return EnhanceResponse(error=True, message="El prompt no puede estar vacío.")

    # Construir prompt enriquecido para contexto de restaurante
    full_prompt = (
        f"Genera una imagen promocional para un restaurante. {prompt.strip()}. "
        "Estilo fotografía gastronómica profesional, alta calidad, colores vibrantes, "
        "imagen cuadrada sin márgenes."
    )

    try:
        response = _client.models.generate_content(
            model=settings.IMAGEN_MODEL,
            contents=full_prompt,
            config=types.GenerateContentConfig(
                response_modalities=["TEXT", "IMAGE"]
            ),
        )

        # Buscar la parte de imagen en la respuesta
        image_bytes = None
        for part in response.candidates[0].content.parts:
            if part.inline_data is not None:
                image_bytes = part.inline_data.data  # bytes PNG
                break

        if not image_bytes:
            return EnhanceResponse(
                error=True,
                message="La IA no generó una imagen para ese prompt. Intenta con una descripción más detallada."
            )

        # Codificar a base64
        img_base64 = base64.b64encode(image_bytes).decode("utf-8")

        logger.info("Imagen generada exitosamente con Gemini Flash Image Generation.")
        return EnhanceResponse(
            image_base64=img_base64,
            error=False,
            message="Imagen generada exitosamente con IA."
        )

    except Exception as e:
        error_str = str(e)
        logger.error(f"Error al generar imagen: {error_str}")

        if "PERMISSION_DENIED" in error_str or "403" in error_str:
            return EnhanceResponse(
                error=True,
                message="API key sin permiso para generación de imágenes. Verifica tu API key en https://aistudio.google.com"
            )
        if "quota" in error_str.lower() or "429" in error_str:
            return EnhanceResponse(
                error=True,
                message="Se superó la cuota de la API. Intenta en unos minutos."
            )
        if "404" in error_str or "NOT_FOUND" in error_str:
            return EnhanceResponse(
                error=True,
                message=(
                    "Modelo de generación de imágenes no disponible con esta API key. "
                    "Asegúrate de que tu API key tenga acceso a Gemini en https://aistudio.google.com"
                )
            )

        return EnhanceResponse(
            error=True,
            message=f"Error al generar imagen: {error_str}"
        )
