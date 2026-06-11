from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class InventarioCreateRequest(BaseModel):
    nombre: str = Field(max_length=100)
    descripcion: str | None = None
    cantidad: Decimal = Field(ge=0)
    unidad_medida: str = Field(max_length=20)
    precio_unitario: Decimal = Field(ge=0)
    categoria: str = Field(max_length=50)
    stock_minimo: Decimal = Field(ge=0)
    proveedor: str | None = None
    codigo: str | None = None
    ubicacion: str | None = None
    fecha_caducidad: date | None = None
    vincular_stock: bool = False


class InventarioUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, max_length=100)
    descripcion: str | None = None
    cantidad: Decimal | None = Field(default=None, ge=0)
    unidad_medida: str | None = Field(default=None, max_length=20)
    precio_unitario: Decimal | None = Field(default=None, ge=0)
    categoria: str | None = Field(default=None, max_length=50)
    stock_minimo: Decimal | None = Field(default=None, ge=0)
    proveedor: str | None = None
    codigo: str | None = None
    ubicacion: str | None = None
    fecha_caducidad: date | None = None
    vincular_stock: bool | None = None


class MovimientoRequest(BaseModel):
    inventario_id: int
    tipo_movimiento: Literal["entrada", "salida", "ajuste"]
    cantidad: Decimal = Field(ge=Decimal("0.01"))
    motivo: str
    documento_referencia: str | None = None
