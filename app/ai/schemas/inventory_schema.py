"""
app/ai/schemas/inventory_schema.py
Modelo de predicción con contexto del negocio e inventario actual.
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class InventoryItem(BaseModel):
    nombre: str
    cantidad: float
    unidad_medida: Optional[str] = None
    categoria: Optional[str] = None


class InventoryPredictionRequest(BaseModel):
    business_type: str = Field(
        ...,
        description="Tipo de negocio: bar, restaurante, café, taquería, etc.",
        examples=["bar"]
    )
    business_name: str = Field(
        ...,
        description="Nombre del negocio",
        examples=["El Rincón del Sabor"]
    )
    location: str = Field(
        ...,
        description="Ciudad o región",
        examples=["Monterrey, Nuevo León, México"]
    )
    current_inventory: List[InventoryItem] = Field(
        default=[],
        description="Inventario actual para personalizar recomendaciones"
    )
    custom_theme: Optional[str] = Field(
        None,
        description="Temas opcionales que el usuario quiere buscar (ej: música, deportes)",
        examples=["partidos de fútbol", "rock"]
    )


class InventoryPredictionResponse(BaseModel):
    prediction: str = Field(..., description="Predicción con eventos y recomendaciones de compra")
    cached_at: Optional[str] = Field(None, description="Fecha de generación (YYYY-MM-DD)")
