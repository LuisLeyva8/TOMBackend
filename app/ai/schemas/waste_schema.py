"""
app/ai/schemas/waste_schema.py
Modelo de desperdicios con inventario completo para recetas.
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class ExpiringIngredient(BaseModel):
    name: str
    expiry_days: int
    quantity: Optional[str] = None
    unit_cost: Optional[float] = None


class InventoryItemSimple(BaseModel):
    nombre: str
    cantidad: float
    unidad_medida: Optional[str] = None


class DailySpecial(BaseModel):
    nombre: str
    descripcion: str
    ingredientes_clave: List[str]
    precio_sugerido: Optional[float] = None


class WasteAlertRequest(BaseModel):
    expiring_items: List[ExpiringIngredient] = Field(
        ...,
        description="Ingredientes próximos a vencer"
    )
    all_inventory: List[InventoryItemSimple] = Field(
        default=[],
        description="Todo el inventario disponible para combinar en recetas"
    )
    business_type: str = Field(
        default="restaurante",
        description="Tipo de negocio"
    )
    restaurant_cuisine: Optional[str] = Field(
        None,
        description="Tipo de cocina: italiana, mexicana, etc."
    )
    exclude_names: Optional[List[str]] = Field(
        default=None,
        description="Nombres de recetas a EVITAR para generar opciones nuevas"
    )


class WasteAlertResponse(BaseModel):
    alert: str
    urgency: str = "media"
    promotions: List[str] = []
    daily_specials: List[DailySpecial] = []
    tip: Optional[str] = None
