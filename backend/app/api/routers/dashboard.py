from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.dashboard_service import DashboardService

router = register(
    APIRouter(
        tags=["dashboard"],
        dependencies=[Depends(require_roles(Rol.ADMIN))],
    )
)

DashboardServiceDep = Annotated[DashboardService, Depends(service(DashboardService))]


@router.get("/dashboard/stats")
async def stats(
    svc: DashboardServiceDep,
    filtro: str = Query("today"),
) -> dict[str, Any]:
    return await svc.stats(filtro)
