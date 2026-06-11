from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.reservaciones import (
    ReservacionCreateRequest,
    ReservacionEstadoRequest,
    ReservacionUpdateRequest,
)
from app.services.reservaciones_service import ReservacionesService

router = register(APIRouter(tags=["reservaciones"], dependencies=[Depends(get_current_user)]))

ReservacionesServiceDep = Annotated[ReservacionesService, Depends(service(ReservacionesService))]


@router.get("/reservaciones")
async def index(
    svc: ReservacionesServiceDep,
    fecha: str | None = None,
) -> dict[str, Any]:
    return await svc.index(fecha)


@router.post("/reservaciones")
async def crear(body: ReservacionCreateRequest, svc: ReservacionesServiceDep) -> dict[str, Any]:
    return await svc.crear(
        body.mesa_id,
        body.nombre_cliente,
        body.fecha,
        body.hora,
        body.personas,
    )


@router.post("/reservaciones/{reservacion_id}/estado")
async def actualizar_estado(
    reservacion_id: int,
    body: ReservacionEstadoRequest,
    svc: ReservacionesServiceDep,
) -> dict[str, Any]:
    return await svc.actualizar_estado(reservacion_id, body.estado)


@router.put("/reservaciones/{reservacion_id}")
async def actualizar(
    reservacion_id: int,
    body: ReservacionUpdateRequest,
    svc: ReservacionesServiceDep,
) -> dict[str, Any]:
    return await svc.actualizar(
        reservacion_id,
        body.mesa_id,
        body.nombre_cliente,
        body.fecha,
        body.hora,
        body.personas,
    )


@router.delete("/reservaciones/{reservacion_id}")
async def eliminar(reservacion_id: int, svc: ReservacionesServiceDep) -> dict[str, Any]:
    return await svc.eliminar(reservacion_id)
