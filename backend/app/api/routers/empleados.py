from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.api.deps import CurrentUser, get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.empleados import EmpleadoCreateRequest, EmpleadoUpdateRequest
from app.services.empleados_service import EmpleadosService

router = register(APIRouter(tags=["empleados"], dependencies=[Depends(get_current_user)]))

EmpleadosServiceDep = Annotated[EmpleadosService, Depends(service(EmpleadosService))]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.get("/empleados")
async def listar(
    request: Request, _user: CurrentUser, empleados: EmpleadosServiceDep
) -> dict[str, Any]:
    return await empleados.listar(str(request.base_url))


@router.post("/empleados")
async def crear(
    body: EmpleadoCreateRequest,
    request: Request,
    user: CurrentUser,
    empleados: EmpleadosServiceDep,
) -> dict[str, Any]:
    return await empleados.crear(body, user.id, _client_ip(request))


@router.put("/empleados/{empleado_id}")
async def actualizar(
    empleado_id: int,
    body: EmpleadoUpdateRequest,
    request: Request,
    user: CurrentUser,
    empleados: EmpleadosServiceDep,
) -> dict[str, Any]:
    return await empleados.actualizar(empleado_id, body, user.id, _client_ip(request))


@router.delete("/empleados/{empleado_id}")
async def eliminar(
    empleado_id: int,
    request: Request,
    user: CurrentUser,
    empleados: EmpleadosServiceDep,
) -> dict[str, Any]:
    return await empleados.eliminar(empleado_id, user.id, _client_ip(request))


@router.get("/empleados/login-logs")
async def login_logs(
    request: Request,
    _user: CurrentUser,
    empleados: EmpleadosServiceDep,
) -> dict[str, Any]:
    return await empleados.listar(str(request.base_url))
