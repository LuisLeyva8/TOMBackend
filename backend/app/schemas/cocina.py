from pydantic import BaseModel, field_validator


class CocinaEstadoRequest(BaseModel):
    orden_id: int
    estado: str

    @field_validator("orden_id", "estado", mode="before")
    @classmethod
    def not_empty(cls, v: object) -> object:
        if v is None or v == "":
            raise ValueError("Este campo es requerido")
        return v


class RechazarItemRequest(BaseModel):
    orden_id: int
    producto_id: int
    motivo: str = "Agotado"


class MarcarItemsRequest(BaseModel):
    orden_id: int
    item_ids: list[int]


class RevertirItemRequest(BaseModel):
    orden_id: int
    item_id: int
