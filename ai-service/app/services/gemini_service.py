"""
services/gemini_service.py
Servicio central que maneja TODA la comunicación con Gemini API.
Versión 2 con Google Search grounding para búsqueda de eventos en tiempo real.
"""
import logging
import json
import google.generativeai as genai
from google.generativeai import types
from app.config import settings

logger = logging.getLogger(__name__)

# Configuración única al importar el módulo
genai.configure(api_key=settings.GEMINI_API_KEY)

SYSTEM_RESTAURANT = (
    "Eres un asesor experto en gestión de restaurantes, bares y negocios de comida en México. "
    "Siempre respondes en español, de forma concisa y altamente accionable. "
    "Priorizas ideas que generen ventas inmediatas y reduzcan pérdidas. "
    "Si no tienes datos suficientes, indicas qué información adicional necesitarías."
)


def _model_no_search() -> genai.GenerativeModel:
    """Modelo sin Google Search (para respuestas rápidas con datos ya provistos)."""
    return genai.GenerativeModel(
        model_name=settings.GEMINI_MODEL,
        system_instruction=SYSTEM_RESTAURANT,
    )


def _model_with_search() -> genai.GenerativeModel:
    """
    Modelo con Google Search grounding (para buscar eventos, festividades, partidos).
    Requiere gemini-2.0-flash o superior.
    """
    model_name = settings.GEMINI_MODEL
    # gemini-pro no soporta search, forzamos flash si es necesario
    if "pro" in model_name and "flash" not in model_name:
        model_name = "gemini-1.5-flash"

    return genai.GenerativeModel(
        model_name=model_name,
        system_instruction=SYSTEM_RESTAURANT,
        tools=[{"google_search": {}}],
    )


# ─── 1. Predicción de Inventario con búsqueda de eventos ─────────────────────

async def analyze_sales_trends(
    business_type: str,
    business_name: str,
    location: str,
    current_inventory: list[dict],
    custom_theme: str | None = None,
) -> str:
    """
    Busca eventos locales con Google Search y genera predicción de inventario
    personalizada al tipo de negocio y ubicación.

    Args:
        business_type: 'bar', 'restaurante', 'café', etc.
        business_name: Nombre del negocio
        location: Ciudad o región (ej: "Monterrey, México")
        current_inventory: Lista de items del inventario con nombre y cantidad
    Returns:
        Predicción en texto natural con recomendaciones de compra.
    """
    # Truncamos el inventario a 15 items máximo para no superar cuotas gratuitas de tokens
    inventory_str = json.dumps(current_inventory[:15], ensure_ascii=False)
    
    theme_instruction = ""
    if custom_theme:
        theme_instruction = f"\n⚠️ EL CLIENTE TIENE INTERÉS ESPECÍFICO EN EVENTOS DE: '{custom_theme}'. Asegúrate de enfocar tu búsqueda y recomendaciones principalmente en este tema."

    prompt = f"""
Eres el asesor de un {business_type} llamado "{business_name}" ubicado en {location}.
{theme_instruction}

PASO 1 — Usa Google Search para buscar eventos en tiempo real:
- Principalmente busca noticias y fechas sobre: {custom_theme if custom_theme else 'conciertos, partidos deportivos, ferias locales o días festivos'}
- Ubicación de la búsqueda: {location}
- Asegúrate de obtener fechas exactas y relevancia de los eventos encontrados en los próximos 14 a 30 días.


PASO 2 — Con base en los eventos encontrados y conociendo que es un {business_type}, 
genera recomendaciones concretas de inventario.

Inventario actual del negocio:
{inventory_str}

Tu respuesta debe incluir:
1. **Eventos detectados:** Lista 2-3 eventos próximos relevantes con fecha
2. **Impacto esperado:** Qué productos tendrán mayor demanda y por qué
3. **Compras recomendadas:** Lista específica de qué comprar más y en qué cantidad
4. **Consejo especial:** Una acción de marketing o preparación para el evento más importante

Responde de forma clara, con emojis para hacer la lectura rápida. Máximo 200 palabras.
"""

    try:
        model = _model_with_search()
        response = await model.generate_content_async(
            prompt,
            generation_config=types.GenerationConfig(temperature=0.7),
        )
        return response.text.strip()
    except Exception as e:
        logger.error(f"[GeminiService] analyze_sales_trends error: {e}")
        # Fallback sin search
        try:
            logger.warning("[GeminiService] Fallback sin Google Search")
            model_simple = _model_no_search()
            response2 = await model_simple.generate_content_async(prompt.replace(
                "PASO 1 — Usa Google Search para buscar:",
                "PASO 1 — Considera eventos típicos del calendario mexicano:"
            ))
            return response2.text.strip()
        except Exception as e2:
            raise RuntimeError(f"Error al comunicarse con Gemini: {str(e2)}")


# ─── 2. Recomendaciones de Menú (cross-sell para mesero) ─────────────────────

async def recommend_menu_items(
    ordered_items: list[dict],
    available_products: list[dict],
    table_context: str | None = None,
) -> tuple[list[dict], str]:
    """
    Genera un 'pitch' de ventas adicionales para el mesero con base en
    lo que el cliente ya ordenó y lo que hay disponible en el menú.

    Args:
        ordered_items: Items ya en la orden [{nombre, precio, cantidad}]
        available_products: Productos disponibles del menú [{nombre, precio, categoria}]
        table_context: Contexto opcional (ej: 'pareja', 'familia')
    Returns:
        Tupla (lista de recomendaciones con precio, pitch para el mesero)
    """
    ordered_str = json.dumps(ordered_items, ensure_ascii=False)
    # Truncamos los productos disponibles para evitar el límite de cuota
    available_str = json.dumps(available_products[:15], ensure_ascii=False)
    ctx = f"\nContexto de la mesa: {table_context}" if table_context else ""

    prompt = f"""
Un cliente está ordenando en un restaurante.{ctx}

Lo que el cliente ya ordenó:
{ordered_str}

Productos disponibles en el menú (solo recomienda de esta lista):
{available_str}

Genera un pitch de ventas profesional para el mesero que incluya 2-4 recomendaciones.
La selección debe basarse en:
- Maridaje y complementación gastronómica
- Oportunidad de upsell (postre, bebida premium, entrada)
- Solo productos de la lista disponible

Responde ÚNICAMENTE en JSON válido:
{{
  "recommendations": [
    {{
      "nombre": "nombre exacto del producto",
      "precio": 0.00,
      "razon": "Por qué combina perfecto (máx 1 oración)"
    }}
  ],
  "pitch": "Frase corta y natural que el mesero puede decir al cliente (máx 2 oraciones)"
}}
"""

    try:
        model = _model_no_search()
        response = await model.generate_content_async(
            prompt,
            generation_config=types.GenerationConfig(temperature=0.4),
        )
        text = response.text.strip()

        # Limpiar markdown fences
        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text)
        recommendations = parsed.get("recommendations", [])
        pitch = parsed.get("pitch", "")
        return recommendations, pitch
    except json.JSONDecodeError:
        logger.warning("[GeminiService] JSON parse failed on menu recommendations")
        return [], response.text.strip()
    except Exception as e:
        logger.error(f"[GeminiService] recommend_menu_items error: {e}")
        raise RuntimeError(f"Error al comunicarse con Gemini: {str(e)}")


# ─── 3. Gestión de Desperdicios con recetas ───────────────────────────────────

async def detect_waste_risk(
    expiring_items: list[dict],
    all_inventory: list[dict],
    business_type: str = "restaurante",
    restaurant_cuisine: str | None = None,
) -> dict:
    """
    Analiza inventario próximo a caducar, sugiere platos/promociones y genera
    10 recetas como especial del día/semana.

    Args:
        expiring_items: Items próximos a vencer [{name, expiry_days, quantity}]
        all_inventory: Todo el inventario disponible (para combinar en recetas)
        business_type: Tipo de negocio
        restaurant_cuisine: Tipo de cocina
    Returns:
        Dict con alert, urgency, promos, recipes
    """
    expiring_str = json.dumps(expiring_items, ensure_ascii=False)
    # Limitar el inventario a combinar para no rebasar cuotas
    inventory_str = json.dumps(all_inventory[:15], ensure_ascii=False)
    cuisine = restaurant_cuisine or "variada"

    prompt = f"""
Eres el chef consultor de un {business_type} con cocina {cuisine}.

Ingredientes PRÓXIMOS A VENCER (urgente usar):
{expiring_str}

Inventario disponible para combinar:
{inventory_str}

Genera un plan completo anti-desperdicio. Responde SOLO en JSON válido:
{{
  "alert": "Resumen ejecutivo del riesgo (2-3 oraciones)",
  "urgency": "alta|media|baja",
  "promotions": [
    "Descripción de promoción 1 para usar los ingredientes en riesgo",
    "Descripción de promoción 2"
  ],
  "daily_specials": [
    {{
      "nombre": "Nombre del platillo especial",
      "descripcion": "Descripción breve y apetitosa",
      "ingredientes_clave": ["ingrediente1", "ingrediente2"],
      "precio_sugerido": 0.00
    }}
  ],
  "tip": "Consejo adicional para maximizar el aprovechamiento"
}}

Genera mínimo 5 y máximo 10 daily_specials con nombres creativos y descripciones atractivas.
"""

    try:
        model = _model_no_search()
        response = await model.generate_content_async(
            prompt,
            generation_config=types.GenerationConfig(temperature=0.6),
        )
        text = response.text.strip()

        if "```" in text:
            text = text.split("```")[1]
            if text.startswith("json"):
                text = text[4:]

        parsed = json.loads(text)
        return {
            "alert": parsed.get("alert", ""),
            "urgency": parsed.get("urgency", "media"),
            "promotions": parsed.get("promotions", []),
            "daily_specials": parsed.get("daily_specials", []),
            "tip": parsed.get("tip", ""),
        }
    except json.JSONDecodeError:
        logger.warning("[GeminiService] JSON parse failed on waste detection")
        return {
            "alert": response.text.strip(),
            "urgency": "media",
            "promotions": [],
            "daily_specials": [],
            "tip": "",
        }
    except Exception as e:
        logger.error(f"[GeminiService] detect_waste_risk error: {e}")
        raise RuntimeError(f"Error al comunicarse con Gemini: {str(e)}")
