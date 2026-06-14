from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import HTMLResponse

from app.api.deps import get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.reportes_service import ReportesService
from app.services.reportes_pdf_service import ReportesPDFService

router = register(
    APIRouter(
        tags=["reportes"],
        dependencies=[Depends(require_roles(Rol.ADMIN))],
    )
)

ReportesServiceDep = Annotated[ReportesService, Depends(service(ReportesService))]
ReportesPDFServiceDep = Annotated[ReportesPDFService, Depends(service(ReportesPDFService))]


@router.get("/reportes")
async def reportes(
    svc: ReportesServiceDep,
    tipo: str = Query("ventas"),
    desde: str | None = Query(None),
    hasta: str | None = Query(None),
    inicio: str | None = Query(None),
    fin: str | None = Query(None),
) -> dict[str, Any]:
    # Accept both naming conventions; `desde`/`hasta` (frontend) and `inicio`/`fin` (legacy)
    return await svc.generar(tipo, desde or inicio, hasta or fin)


@router.get("/reportes/pdf", response_class=HTMLResponse)
async def reportes_pdf(
    svc: ReportesPDFServiceDep,
    tipo: str = Query("ventas"),
    desde: str | None = Query(None),
    hasta: str | None = Query(None),
) -> HTMLResponse:
    html = await svc.generar_html(tipo, desde, hasta)
    return HTMLResponse(content=html)


@router.get("/reporte_directo.php")
async def ticket(
    svc: ReportesServiceDep,
    orden_id: int = Query(...),
) -> dict[str, Any]:
    return await svc.ticket(orden_id)
