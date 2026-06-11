from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.inventario import InventarioCreateRequest, InventarioUpdateRequest, MovimientoRequest
from app.services.inventario_service import InventarioService

router = register(APIRouter(tags=["inventario"]))

InventarioServiceDep = Annotated[InventarioService, Depends(service(InventarioService))]


@router.get("/inventario")
async def listar(
    _: CurrentUser,
    svc: InventarioServiceDep,
    buscar: str | None = None,
    categoria: str | None = None,
    stock_critico: str | None = None,
) -> dict[str, Any]:
    return await svc.listar(buscar, categoria, stock_critico)


@router.get("/inventario/categorias")
async def categorias(_: CurrentUser, svc: InventarioServiceDep) -> dict[str, Any]:
    return await svc.categorias()


@router.patch("/inventario/movimiento")
async def registrar_movimiento(
    body: MovimientoRequest, user: CurrentUser, svc: InventarioServiceDep
) -> dict[str, Any]:
    return await svc.registrar_movimiento(body, user.id)


@router.get("/inventario/{inventario_id}")
async def detalle(inventario_id: int, _: CurrentUser, svc: InventarioServiceDep) -> dict[str, Any]:
    return await svc.detalle(inventario_id)


@router.get("/inventario/{inventario_id}/historial")
async def historial(inventario_id: int, _: CurrentUser, svc: InventarioServiceDep) -> dict[str, Any]:
    return await svc.historial(inventario_id)


@router.post("/inventario")
async def crear(
    body: InventarioCreateRequest, _: CurrentUser, svc: InventarioServiceDep
) -> dict[str, Any]:
    return await svc.crear(body)


@router.put("/inventario/{inventario_id}")
async def actualizar(
    inventario_id: int,
    body: InventarioUpdateRequest,
    _: CurrentUser,
    svc: InventarioServiceDep,
) -> dict[str, Any]:
    return await svc.actualizar(inventario_id, body)


@router.delete("/inventario/{inventario_id}")
async def eliminar(inventario_id: int, _: CurrentUser, svc: InventarioServiceDep) -> dict[str, Any]:
    return await svc.eliminar(inventario_id)
