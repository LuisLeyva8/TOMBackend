from decimal import Decimal

from pydantic import BaseModel, Field


class GrupoModificadorCreateRequest(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    seleccion_multiple: bool = True


class GrupoModificadorUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    seleccion_multiple: bool | None = None
    activo: int | None = Field(default=None, ge=0, le=1)


class ModificadorCreateRequest(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    precio_extra: Decimal = Field(default=Decimal("0.00"), ge=0)
    por_defecto: bool = False
    orden: int = 0


class ModificadorUpdateRequest(BaseModel):
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    precio_extra: Decimal | None = Field(default=None, ge=0)
    por_defecto: bool | None = None
    activo: int | None = Field(default=None, ge=0, le=1)
    orden: int | None = None
