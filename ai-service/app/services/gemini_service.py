"""
services/gemini_service.py
Servicio central que maneja TODA la comunicación con Gemini API.
Versión 3 — Migrado a google-genai SDK (google.generativeai deprecado).
"""
import logging
import json
from google import genai
from google.genai import types
from app.config import settings

logger = logging.getLogger(__name__)

# Cliente único del SDK nuevo
_client = genai.Client(api_key=settings.GEMINI_API_KEY)


def _generate(prompt: str, temperature: float = 0.7, use_search: bool = False) -> str:
    """Genera texto con Gemini usando el nuevo SDK google-genai."""
    tools = None
    if use_search:
        tools = [types.Tool(google_search=types.GoogleSearch())]
    config = types.GenerateContentConfig(
        temperature=temperature,
        tools=tools,
    )
    response = _client.models.generate_content(
        model=settings.GEMINI_MODEL,
        contents=prompt,
        config=config,
    )
    return response.text.strip()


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
        return _generate(prompt, temperature=0.7, use_search=True)
    except Exception as e:
        logger.error(f"[GeminiService] analyze_sales_trends error: {e}")
        try:
            logger.warning("[GeminiService] Fallback sin Google Search")
            return _generate(prompt.replace(
                "PASO 1 — Usa Google Search para buscar:",
                "PASO 1 — Considera eventos típicos del calendario mexicano:"
            ), temperature=0.7, use_search=False)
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
        text = _generate(prompt, temperature=0.4)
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
        return [], text
    except Exception as e:
        logger.error(f"[GeminiService] recommend_menu_items error: {e}")
        raise RuntimeError(f"Error al comunicarse con Gemini: {str(e)}")


# ─── 3. Gestión de Desperdicios con recetas ───────────────────────────────────

async def detect_waste_risk(
    expiring_items: list[dict],
    all_inventory: list[dict],
    business_type: str = "restaurante",
    restaurant_cuisine: str | None = None,
    exclude_names: list[str] | None = None,
) -> dict:
    """
    Analiza inventario próximo a caducar, sugiere platos/promociones y genera
    10 recetas como especial del día/semana.

    Args:
        expiring_items: Items próximos a vencer [{name, expiry_days, quantity}]
        all_inventory: Todo el inventario disponible (para combinar en recetas)
        business_type: Tipo de negocio
        restaurant_cuisine: Tipo de cocina
        exclude_names: Nombres de recetas que ya se mostraron y se deben evitar.
    Returns:
        Dict con alert, urgency, promos, recipes
    """
    expiring_str = json.dumps(expiring_items, ensure_ascii=False)
    # Limitar el inventario a combinar para no rebasar cuotas
    inventory_str = json.dumps(all_inventory[:30], ensure_ascii=False)
    cuisine = restaurant_cuisine or "variada"

    exclude_instruction = ""
    if exclude_names:
        exclude_instruction = f"""
⚠️ REGLAS DE ORO PARA ESTA SOLICITUD (VARIEDAD OBLIGATORIA):
- PROHIBIDO repetir o inspirarse en estas recetas anteriores: {', '.join(exclude_names)}.
- PROHIBIDO usar palabras clave de esos nombres.
- Genera ideas RADICALMENTE distintas (si antes era asado, ahora que sea frío; si antes era pasta, ahora que sea sopa).
- Usa técnicas de cocción y presentaciones que no se hayan usado hoy.
"""

    prompt = f"""
Eres el chef ejecutivo de un {business_type} con cocina {cuisine}. Tu misión es evitar el desperdicio con creatividad extrema.
{exclude_instruction}

Ingredientes CRÍTICOS (próximos a vencer, úsalos como base):
{expiring_str}

Resto del Inventario (úsalo para complementar):
{inventory_str}

Instrucciones para generar el plan anti-desperdicio:
1. Analiza los ingredientes críticos y busca combinaciones NO CONVENCIONALES con el resto del inventario.
2. Genera entre 5 y 10 "daily_specials". Cada uno DEBE tener un nombre único, atractivo y profesional.
3. BAJO NINGUNA CIRCUNSTANCIA repitas o menciones recetas similares a las que están en la lista de excluidas.
4. Queremos VARIEDAD: Si ya hiciste ensaladas, ahora sugiere platos fuertes, pastas, bocadillos o sopas.
5. El tono debe ser de un Chef experto proponiendo soluciones brillantes.

Responde ÚNICAMENTE en JSON válido:
{{
  "alert": "Diagnóstico rápido del riesgo (máx 2 oraciones)",
  "urgency": "alta|media|baja",
  "promotions": [
    "Promoción creativa 1",
    "Promoción creativa 2"
  ],
  "daily_specials": [
    {{
      "nombre": "Nombre sugerente",
      "descripcion": "Descripción gourmet breve",
      "ingredientes_clave": ["item1", "item2"],
      "precio_sugerido": 0.00
    }}
  ],
  "tip": "Truco de chef pro para conservar o usar estos insumos"
}}
"""

    try:
        # Aumentamos temperatura a 1.0 (máxima creatividad) para forzar variedad
        temp = 1.0 if exclude_names else 0.7
        text = _generate(prompt, temperature=temp)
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
            "alert": text,
            "urgency": "media",
            "promotions": [],
            "daily_specials": [],
            "tip": "",
        }
    except Exception as e:
        logger.error(f"[GeminiService] detect_waste_risk error: {e}")
        raise RuntimeError(f"Error al comunicarse con Gemini: {str(e)}")
