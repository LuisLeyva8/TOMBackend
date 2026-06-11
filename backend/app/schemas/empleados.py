from typing import Literal

from pydantic import BaseModel, Field


class EmpleadoCreateRequest(BaseModel):
    usuario: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=100)
    telefono: str | None = Field(default=None, max_length=20)
    categoria_id: int
    password: str = Field(min_length=6)
    foto: str | None = None


class EmpleadoUpdateRequest(BaseModel):
    usuario: str = Field(min_length=1, max_length=50)
    nombre: str = Field(min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=100)
    telefono: str | None = Field(default=None, max_length=20)
    categoria_id: int
    estado: Literal["activo", "inactivo"] | None = None
    password: str | None = None
    foto: str | None = None

    def foto_enviada(self) -> bool:
        return "foto" in self.model_fields_set
