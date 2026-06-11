from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.configuracion import NegocioUpdateRequest, PerfilUpdateRequest
from app.services.configuracion_service import ConfiguracionService

router = register(APIRouter(tags=["configuracion"], dependencies=[Depends(get_current_user)]))

ConfiguracionServiceDep = Annotated[ConfiguracionService, Depends(service(ConfiguracionService))]


@router.get("/negocio")
async def get_negocio(configuracion: ConfiguracionServiceDep) -> dict[str, Any]:
    return await configuracion.get_negocio()


@router.post("/negocio")
async def update_negocio(
    body: NegocioUpdateRequest, configuracion: ConfiguracionServiceDep
) -> dict[str, Any]:
    return await configuracion.update_negocio(body)


@router.get("/perfil")
async def get_perfil(
    request: Request, user: CurrentUser, configuracion: ConfiguracionServiceDep
) -> dict[str, Any]:
    return configuracion.get_perfil(user, str(request.base_url))


@router.post("/perfil")
async def update_perfil(
    body: PerfilUpdateRequest, user: CurrentUser, configuracion: ConfiguracionServiceDep
) -> dict[str, Any]:
    return await configuracion.update_perfil(user.id, body)
