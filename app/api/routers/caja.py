from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request  # noqa: F401 — Depends used inline

from app.api.deps import CurrentUser, get_current_user
from app.api.routers import register
from app.core.ratelimit import throttle
from app.dependencies.services import service
from app.schemas.caja import (
    AbrirCajaRequest,
    CorteRequest,
    GuardarFacturacionRequest,
    RevalidarAdminRequest,
    ToggleQrRequest,
)
from app.services.caja_service import CajaService

router = register(APIRouter(tags=["caja"], dependencies=[Depends(get_current_user)]))

CajaServiceDep = Annotated[CajaService, Depends(service(CajaService))]


@router.post("/caja/abrir")
async def abrir_caja(
    body: AbrirCajaRequest,
    request: Request,
    user: CurrentUser,
    svc: CajaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.abrir_caja(user, body.monto_inicial, ip)


@router.get("/caja")
async def get_data(
    svc: CajaServiceDep,
    user: CurrentUser,
    fecha: str | None = Query(None),
    mesa: str = Query(""),
    mesero_id: str = Query(""),
    orden_id: int = Query(0),
    limit: int = Query(50),
    page: int = Query(1),
    limit_cancel: int = Query(50),
    page_cancel: int = Query(1),
    limit_cortes: int = Query(50),
    page_cortes: int = Query(1),
) -> dict[str, Any]:
    return await svc.get_data(
        user,
        fecha=fecha,
        mesa=mesa,
        mesero_id=mesero_id,
        orden_id=orden_id,
        limit=limit,
        page=page,
        limit_cancel=limit_cancel,
        page_cancel=page_cancel,
        limit_cortes=limit_cortes,
        page_cortes=page_cortes,
    )


@router.post("/caja/corte")
async def generar_corte(
    body: CorteRequest,
    request: Request,
    user: CurrentUser,
    svc: CajaServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.generar_corte(
        user,
        tipo=body.tipo,
        fecha=body.fecha,
        orden_inicio=body.orden_inicio,
        ip=ip,
        forzar_cierre=body.forzar_cierre,
    )


@router.get("/caja/corte/{corte_id}")
async def corte_detalle(corte_id: int, user: CurrentUser, svc: CajaServiceDep) -> dict[str, Any]:
    return await svc.corte_detalle(user, corte_id)


@router.get("/caja/facturacion")
async def get_facturacion(
    svc: CajaServiceDep,
    orden_id: int | None = Query(None),
    token: str | None = Query(None),
) -> dict[str, Any]:
    return await svc.get_facturacion(orden_id, token)


@router.post("/caja/facturacion")
async def guardar_facturacion(body: GuardarFacturacionRequest, svc: CajaServiceDep) -> dict[str, Any]:
    return await svc.guardar_facturacion(body)


@router.post("/caja/toggle-qr")
async def toggle_qr(body: ToggleQrRequest, svc: CajaServiceDep) -> dict[str, Any]:
    return await svc.toggle_qr(body.factura_id, body.enabled)


@router.post("/caja/revalidar-admin", dependencies=[Depends(throttle("revalidar-admin", 5, 60))])
async def revalidar_admin(
    body: RevalidarAdminRequest,
    svc: CajaServiceDep,
) -> dict[str, Any]:
    return await svc.revalidar_admin(body.usuario, body.password)
