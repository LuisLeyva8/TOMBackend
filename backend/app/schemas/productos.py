from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class ProductoCreateRequest(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    precio: Decimal = Field(ge=0)
    categoria: str = Field(min_length=1, max_length=50)
    descripcion: str | None = None
    imagen: str | None = None


class ProductoUpdateRequest(ProductoCreateRequest):
    remove_imagen: bool | str | None = None

    def imagen_enviada(self) -> bool:
        return "imagen" in self.model_fields_set

    def quiere_remover_imagen(self) -> bool:
        return self.remove_imagen is True or self.remove_imagen == "true"


class ToggleRequest(BaseModel):
    habilitado: Literal[0, 1]


class ToggleMenuRequest(BaseModel):
    show_in_menu: Literal[0, 1]
