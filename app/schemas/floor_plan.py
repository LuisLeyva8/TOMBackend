from pydantic import BaseModel


class ZoneCreate(BaseModel):
    nombre: str
    orden: int = 0


class ZoneUpdate(BaseModel):
    nombre: str | None = None
    orden: int | None = None
    activa: bool | None = None


class ObjectCreate(BaseModel):
    zone_id: int
    object_type: str
    label: str | None = None
    pos_x: float = 100.0
    pos_y: float = 100.0
    width: float = 80.0
    height: float = 80.0
    rotation: float = 0.0
    shape: str | None = None
    color: str | None = None
    font_size: int | None = None
    z_index: int = 1
    mesa_id: int | None = None
    extra_props: str | None = None


class ObjectUpdate(BaseModel):
    zone_id: int | None = None
    label: str | None = None
    pos_x: float | None = None
    pos_y: float | None = None
    width: float | None = None
    height: float | None = None
    rotation: float | None = None
    shape: str | None = None
    color: str | None = None
    font_size: int | None = None
    z_index: int | None = None
    mesa_id: int | None = None
    extra_props: str | None = None


class BatchPositionItem(BaseModel):
    id: int
    pos_x: float
    pos_y: float
    rotation: float | None = None


class BatchPositionUpdate(BaseModel):
    objects: list[BatchPositionItem]
