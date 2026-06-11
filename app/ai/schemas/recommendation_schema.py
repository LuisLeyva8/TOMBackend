"""
app/ai/schemas/recommendation_schema.py
Modelo de recomendación de menú con productos disponibles reales.
"""
from pydantic import BaseModel, Field
from typing import List, Optional


class OrderedItem(BaseModel):
    nombre: str
    precio: float
    cantidad: int = 1


class AvailableProduct(BaseModel):
    nombre: str
    precio: float
    categoria: Optional[str] = None
    descripcion: Optional[str] = None


class RecommendedItem(BaseModel):
    nombre: str
    precio: float
    razon: str


class MenuRecommendationRequest(BaseModel):
    ordered_items: List[OrderedItem] = Field(
        ...,
        description="Items que el cliente ya ordenó"
    )
    available_products: List[AvailableProduct] = Field(
        ...,
        description="Productos disponibles en el menú (del DB)"
    )
    table_context: Optional[str] = Field(
        None,
        description="Contexto: pareja, familia, grupo de negocios"
    )


class MenuRecommendationResponse(BaseModel):
    recommendations: List[RecommendedItem]
    pitch: str = Field(..., description="Frase que el mesero puede decir al cliente")
