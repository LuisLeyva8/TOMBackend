from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.reportes_service import ReportesService

router = register(
    APIRouter(
        tags=["reportes"],
        dependencies=[Depends(require_roles(Rol.ADMIN))],
    )
)

ReportesServiceDep = Annotated[ReportesService, Depends(service(ReportesService))]


@router.get("/reportes")
async def reportes(
    svc: ReportesServiceDep,
    tipo: str = Query("ventas"),
    inicio: str | None = Query(None),
    fin: str | None = Query(None),
) -> dict[str, Any]:
    return await svc.generar(tipo, inicio, fin)


@router.get("/reporte_directo.php")
async def ticket(
    svc: ReportesServiceDep,
    orden_id: int = Query(...),
) -> dict[str, Any]:
    return await svc.ticket(orden_id)
