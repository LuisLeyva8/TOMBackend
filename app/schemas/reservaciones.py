from pydantic import BaseModel


class ReservacionCreateRequest(BaseModel):
    mesa_id: int
    nombre_cliente: str
    fecha: str
    hora: str
    personas: int
    hora_fin: str | None = None


class ReservacionUpdateRequest(BaseModel):
    mesa_id: int
    nombre_cliente: str
    fecha: str
    hora: str
    personas: int


class ReservacionEstadoRequest(BaseModel):
    estado: str
