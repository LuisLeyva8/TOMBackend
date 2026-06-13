from pydantic import BaseModel


class MesaCreateRequest(BaseModel):
    numero: int
    capacidad: int


class MesaEstadoRequest(BaseModel):
    estado: str


class MesaAsignarRequest(BaseModel):
    mesero_id: int | None = None


class MesaReasignarRequest(BaseModel):
    mesero_id: int


class AbrirMesaRequest(BaseModel):
    mesa_ids: list[int]
    personas: int


class CambiarMesaRequest(BaseModel):
    mesa_actual_id: int
    nueva_mesa_id: int | None = None
    nuevas_mesas_ids: list[int] | None = None


class FusionarMesasRequest(BaseModel):
    mesa_origen_id: int
    mesa_destino_id: int


class SepararMesaRequest(BaseModel):
    mesa_id: int


class MesaUpdateRequest(BaseModel):
    numero: int | None = None
    capacidad: int | None = None
