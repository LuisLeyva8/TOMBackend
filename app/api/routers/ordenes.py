from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Request

from app.api.deps import CurrentUser, get_current_user, require_roles
from app.api.routers import register
from app.dependencies.services import service
from app.domain.roles import Rol
from app.services.ordenes_service import OrdenesService
from app.services.reportes_service import ReportesService

router = register(APIRouter(tags=["ordenes"], dependencies=[Depends(get_current_user)]))

OrdenesServiceDep = Annotated[OrdenesService, Depends(service(OrdenesService))]
ReportesServiceDep = Annotated[ReportesService, Depends(service(ReportesService))]
MeseroOAdmin = Depends(require_roles(Rol.ADMIN, Rol.MESERO))
CajeroOAdmin = Depends(require_roles(Rol.ADMIN, Rol.CAJERO))
AdminOnly = Depends(require_roles(Rol.ADMIN))


# --- Historia de órdenes ---

@router.get("/ordenes")
async def index(
    user: CurrentUser,
    svc: OrdenesServiceDep,
    fecha: str | None = Query(None),
    mesa: str | None = Query(None),
    estado: str | None = Query(None),
    mesero_id: str | None = Query(None),
    limit: int = Query(50),
    offset: int = Query(0),
) -> dict[str, Any]:
    return await svc.index(user, fecha=fecha, mesa=mesa, estado=estado, mesero_id=mesero_id, limit=limit, offset=offset)


@router.get("/ordenes/{orden_id}")
async def detalle(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.detalle(orden_id)


@router.post("/ordenes")
async def crear(
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    mesa = body.get("mesa", "")
    items = body.get("items", [])
    comentarios = body.get("comentarios", "")
    ip = request.client.host if request.client else None
    return await svc.crear(user, mesa=mesa, items_input=items, comentarios=comentarios, ip=ip)


@router.post("/ordenes/{orden_id}/agregar-items")
async def agregar_items(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    items = body.get("items", [])
    ip = request.client.host if request.client else None
    return await svc.agregar_items(orden_id, items, user.id, ip)


@router.post("/ordenes/{orden_id}/cancelar")
async def cancelar(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    motivo = body.get("motivo", "Sin motivo")
    comentarios = body.get("comentarios", "")
    ip = request.client.host if request.client else None
    return await svc.cancelar(orden_id, motivo, comentarios, user, ip)


@router.post("/ordenes/{orden_id}/cancelar-item")
async def cancelar_item(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    producto_id = int(body.get("producto_id", 0))
    cantidad = int(body.get("cantidad", 1))
    motivo = body.get("motivo", "Sin motivo")
    comentarios = body.get("comentarios")
    ip = request.client.host if request.client else None
    return await svc.cancelar_item(orden_id, producto_id, cantidad, motivo, comentarios, user.id, ip)


@router.post("/ordenes/{orden_id}/mover-items", dependencies=[MeseroOAdmin])
async def mover_items(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    mesa_destino_id = int(body.get("mesa_destino_id", 0))
    items = body.get("items", [])
    ip = request.client.host if request.client else None
    return await svc.mover_items(orden_id, mesa_destino_id, items, user, ip)


@router.post("/ordenes/{orden_id}/aplicar-descuento", dependencies=[AdminOnly])
async def aplicar_descuento(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    tipo = body.get("tipo", "")
    valor = float(body.get("valor", 0))
    motivo = body.get("motivo")
    ip = request.client.host if request.client else None
    return await svc.aplicar_descuento(orden_id, tipo, valor, motivo, user, ip)


@router.post("/ordenes/{orden_id}/quitar-descuento", dependencies=[AdminOnly])
async def quitar_descuento(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.quitar_descuento(orden_id, user, ip)


@router.get("/ordenes/{orden_id}/descuentos")
async def listar_descuentos(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.listar_descuentos(orden_id)


@router.post("/ordenes/{orden_id}/items/{item_id}/aplicar-descuento", dependencies=[AdminOnly])
async def aplicar_descuento_item(
    orden_id: int,
    item_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    tipo = body.get("tipo", "")
    valor = float(body.get("valor", 0))
    ip = request.client.host if request.client else None
    return await svc.aplicar_descuento_item(orden_id, item_id, tipo, valor, user, ip)


@router.post("/ordenes/{orden_id}/items/{item_id}/quitar-descuento", dependencies=[AdminOnly])
async def quitar_descuento_item(
    orden_id: int,
    item_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.quitar_descuento_item(orden_id, item_id, user, ip)


@router.post("/ordenes/{orden_id}/cerrar-cuenta")
async def cerrar_cuenta(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.cerrar_cuenta(orden_id)


@router.post("/ordenes/{orden_id}/dividir-cuenta")
async def dividir_cuenta(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    subcuentas = body.get("subcuentas", [])
    ip = request.client.host if request.client else None
    return await svc.dividir_cuenta(orden_id, subcuentas, user.id, ip)


@router.post("/ordenes/{orden_id}/completar")
async def completar(
    orden_id: int,
    request: Request,
    user: CurrentUser,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    ip = request.client.host if request.client else None
    return await svc.completar(orden_id, user.id, ip)


@router.post("/ordenes/{orden_id}/generar-precuenta")
async def generar_precuenta(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.generar_precuenta(orden_id)


@router.post("/ordenes/{orden_id}/capturar-pago")
async def capturar_pago(
    orden_id: int,
    request: Request,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    pagos_detalle = body.get("pagos_detalle", [])
    propina_monto = float(body.get("propina_monto", 0))
    propina_porcentaje = body.get("propina_porcentaje")
    return await svc.capturar_pago(orden_id, pagos_detalle, propina_monto, propina_porcentaje)


@router.post("/ordenes/{orden_id}/cobrar")
async def cobrar(
    orden_id: int,
    request: Request,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    ip = request.client.host if request.client else None
    return await svc.cobrar(orden_id, body.get("metodo_pago"), ip)


@router.post("/ordenes/{orden_id}/entregar-item")
async def entregar_item(
    orden_id: int,
    request: Request,
    svc: OrdenesServiceDep,
) -> dict[str, Any]:
    body = await request.json()
    producto_id = int(body.get("producto_id", 0))
    return await svc.entregar_item(orden_id, producto_id)


@router.post("/ordenes/{orden_id}/entregar-todo")
async def entregar_todo(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.entregar_todo(orden_id)


@router.post("/ordenes/{orden_id}/acusar-notificacion")
async def acusar_notificacion(orden_id: int, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.acusar_notificacion(orden_id)


@router.get("/payment-methods")
async def payment_methods(svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.get_metodos_pago()


# --- Mesero endpoints ---

@router.get("/mesero/activas")
async def activas(user: CurrentUser, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.activas(user)


@router.get("/mesero/mesas")
async def mesas_ordenes(user: CurrentUser, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.get_mesas(user)


@router.get("/mesero/productos")
async def get_productos(svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.get_productos()


@router.get("/mesero/mis-ordenes")
async def mis_ordenes(
    user: CurrentUser,
    svc: OrdenesServiceDep,
    fecha: str | None = Query(None),
) -> dict[str, Any]:
    return await svc.mis_ordenes(user, fecha)


@router.post("/mesero/limpiar-historial")
async def limpiar_historial(user: CurrentUser, svc: OrdenesServiceDep) -> dict[str, Any]:
    return await svc.limpiar_historial(user.id)


# --- Ticket de orden (cajero + admin) ---

@router.get("/ordenes/{orden_id}/ticket", dependencies=[CajeroOAdmin])
async def ticket_orden(
    svc: ReportesServiceDep,
    orden_id: int,
) -> dict[str, Any]:
    return await svc.ticket(orden_id)
