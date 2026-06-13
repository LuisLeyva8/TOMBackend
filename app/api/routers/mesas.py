from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.schemas.mesas import (
    AbrirMesaRequest,
    CambiarMesaRequest,
    FusionarMesasRequest,
    MesaAsignarRequest,
    MesaCreateRequest,
    MesaEstadoRequest,
    MesaReasignarRequest,
    MesaUpdateRequest,
    SepararMesaRequest,
)
from app.services.mesa_service import MesaService

router = register(APIRouter(tags=["mesas"], dependencies=[Depends(get_current_user)]))

MesaServiceDep = Annotated[MesaService, Depends(service(MesaService))]
AdminOnly = Depends(require_roles(Rol.ADMIN))
MeseroOAdmin = Depends(require_roles(Rol.ADMIN, Rol.MESERO))


@router.get("/mesas")
async def index(
    svc: MesaServiceDep,
    estado: str | None = Query(None),
) -> dict[str, Any]:
    return await svc.index(estado)


@router.post("/mesas", dependencies=[AdminOnly])
async def crear(body: MesaCreateRequest, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.crear(body.numero, body.capacidad)


@router.post("/mesas/{mesa_id}/estado", dependencies=[AdminOnly])
async def actualizar_estado(
    mesa_id: int,
    body: MesaEstadoRequest,
    request: Request,
    user: CurrentUser,
    svc: MesaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.actualizar_estado(mesa_id, body.estado, user.id, ip)


@router.post("/mesas/{mesa_id}/asignar", dependencies=[AdminOnly])
async def asignar(mesa_id: int, body: MesaAsignarRequest, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.asignar_mesero(mesa_id, body.mesero_id)


@router.post("/mesas/{mesa_id}/reasignar", dependencies=[AdminOnly])
async def reasignar(mesa_id: int, body: MesaReasignarRequest, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.reasignar_mesero(mesa_id, body.mesero_id)


@router.patch("/mesas/{mesa_id}", dependencies=[AdminOnly])
async def actualizar_propiedades(mesa_id: int, body: MesaUpdateRequest, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.actualizar_propiedades(mesa_id, body.numero, body.capacidad)


@router.delete("/mesas/{mesa_id}", dependencies=[AdminOnly])
async def eliminar(mesa_id: int, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.eliminar(mesa_id)


@router.get("/mesero/mesas/disponibles")
async def disponibles(user: CurrentUser, svc: MesaServiceDep) -> dict[str, Any]:
    return await svc.disponibles(user)


@router.post("/mesero/abrir-mesa")
async def abrir_mesa(
    body: AbrirMesaRequest,
    request: Request,
    user: CurrentUser,
    svc: MesaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.abrir_mesa(body.mesa_ids, body.personas, user, ip)


@router.post("/mesero/cambiar-mesa", dependencies=[MeseroOAdmin])
async def cambiar_mesa(
    body: CambiarMesaRequest,
    request: Request,
    user: CurrentUser,
    svc: MesaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.cambiar_mesa(body.mesa_actual_id, body.nueva_mesa_id, body.nuevas_mesas_ids, user, ip)


@router.post("/mesero/mesas/fusionar", dependencies=[MeseroOAdmin])
async def fusionar_mesas(
    body: FusionarMesasRequest,
    request: Request,
    user: CurrentUser,
    svc: MesaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.fusionar_mesas(body.mesa_origen_id, body.mesa_destino_id, user, ip)


@router.post("/mesero/mesas/separar", dependencies=[MeseroOAdmin])
async def separar_mesa(
    body: SepararMesaRequest,
    request: Request,
    user: CurrentUser,
    svc: MesaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.separar_mesa(body.mesa_id, user, ip)
