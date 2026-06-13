from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.schemas.modificadores import (
    GrupoModificadorCreateRequest,
    GrupoModificadorUpdateRequest,
    ModificadorCreateRequest,
    ModificadorUpdateRequest,
)
from app.services.modificadores_service import ModificadoresService

router = register(APIRouter(tags=["modificadores"], dependencies=[Depends(get_current_user)]))

ModificadoresServiceDep = Annotated[ModificadoresService, Depends(service(ModificadoresService))]
AdminOnly = Depends(require_roles(Rol.ADMIN))


def _ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/productos/{producto_id}/modificadores")
async def listar(producto_id: int, svc: ModificadoresServiceDep) -> dict[str, Any]:
    return await svc.listar_por_producto(producto_id)


@router.post("/productos/{producto_id}/modificadores/grupos", dependencies=[AdminOnly])
async def crear_grupo(
    producto_id: int,
    body: GrupoModificadorCreateRequest,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.crear_grupo(producto_id, body, user.id, _ip(request))


@router.get("/promociones/{promocion_id}/modificadores")
async def listar_promo(promocion_id: int, svc: ModificadoresServiceDep) -> dict[str, Any]:
    return await svc.listar_por_promocion(promocion_id)


@router.post("/promociones/{promocion_id}/modificadores/grupos", dependencies=[AdminOnly])
async def crear_grupo_promo(
    promocion_id: int,
    body: GrupoModificadorCreateRequest,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.crear_grupo_promocion(promocion_id, body, user.id, _ip(request))


@router.post("/modificadores/grupos/{grupo_id}", dependencies=[AdminOnly])
async def actualizar_grupo(
    grupo_id: int,
    body: GrupoModificadorUpdateRequest,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.actualizar_grupo(grupo_id, body, user.id, _ip(request))


@router.delete("/modificadores/grupos/{grupo_id}", dependencies=[AdminOnly])
async def eliminar_grupo(
    grupo_id: int,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.eliminar_grupo(grupo_id, user.id, _ip(request))


@router.post("/modificadores/grupos/{grupo_id}/items", dependencies=[AdminOnly])
async def crear_modificador(
    grupo_id: int,
    body: ModificadorCreateRequest,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.crear_modificador(grupo_id, body, user.id, _ip(request))


@router.post("/modificadores/{modificador_id}", dependencies=[AdminOnly])
async def actualizar_modificador(
    modificador_id: int,
    body: ModificadorUpdateRequest,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.actualizar_modificador(modificador_id, body, user.id, _ip(request))


@router.delete("/modificadores/{modificador_id}", dependencies=[AdminOnly])
async def eliminar_modificador(
    modificador_id: int,
    request: Request,
    user: CurrentUser,
    svc: ModificadoresServiceDep,
) -> dict[str, Any]:
    return await svc.eliminar_modificador(modificador_id, user.id, _ip(request))
