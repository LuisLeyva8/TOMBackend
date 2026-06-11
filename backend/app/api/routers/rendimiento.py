from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.rendimiento_service import RendimientoService

router = register(
    APIRouter(
        tags=["rendimiento"],
        dependencies=[Depends(require_roles(Rol.ADMIN))],
    )
)

RendimientoServiceDep = Annotated[RendimientoService, Depends(service(RendimientoService))]


@router.get("/rendimiento")
async def get_estadisticas(
    svc: RendimientoServiceDep,
    fecha_inicio: str | None = Query(None),
    fecha_fin: str | None = Query(None),
) -> dict[str, Any]:
    return await svc.get_estadisticas(fecha_inicio, fecha_fin)
