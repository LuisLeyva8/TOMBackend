from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.schemas.cocina import (
    CocinaEstadoRequest,
    MarcarItemsRequest,
    RechazarItemRequest,
    RevertirItemRequest,
)
from app.services.cocina_service import CocinaService

router = register(
    APIRouter(
        tags=["cocina"],
        dependencies=[Depends(require_roles(Rol.ADMIN, Rol.COCINERO))],
    )
)

CocinaServiceDep = Annotated[CocinaService, Depends(service(CocinaService))]


@router.get("/cocina")
async def get_data(user: CurrentUser, svc: CocinaServiceDep) -> dict[str, Any]:
    return await svc.get_data(user)


@router.post("/cocina/estado")
async def actualizar_estado(
    body: CocinaEstadoRequest,
    request: Request,
    user: CurrentUser,
    svc: CocinaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.actualizar_estado(body, user.id, ip)


@router.post("/cocina/rechazar-item")
async def rechazar_item(
    body: RechazarItemRequest,
    request: Request,
    user: CurrentUser,
    svc: CocinaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.rechazar_item(body, user.id, ip)


@router.post("/cocina/marcar-items")
async def marcar_items(
    body: MarcarItemsRequest,
    request: Request,
    user: CurrentUser,
    svc: CocinaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.marcar_items(body, user.id, ip)


@router.post("/cocina/revertir-item")
async def revertir_item(
    body: RevertirItemRequest,
    request: Request,
    user: CurrentUser,
    svc: CocinaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.revertir_item(body, user.id, ip)
