from typing import Annotated, Any

from fastapi import APIRouter, Depends

from app.api.deps import get_current_user
from app.api.routers import register
from app.dependencies.services import service
from app.schemas.productos import (
    ProductoCreateRequest,
    ProductoUpdateRequest,
    ToggleMenuRequest,
    ToggleRequest,
)
from app.services.productos_service import ProductosService

router = register(APIRouter(tags=["productos"], dependencies=[Depends(get_current_user)]))

ProductosServiceDep = Annotated[ProductosService, Depends(service(ProductosService))]


@router.get("/productos")
async def listar(productos: ProductosServiceDep) -> dict[str, Any]:
    return await productos.listar()


@router.post("/productos")
async def crear(body: ProductoCreateRequest, productos: ProductosServiceDep) -> dict[str, Any]:
    return await productos.crear(body)


@router.post("/productos/{producto_id}")
async def actualizar(
    producto_id: int, body: ProductoUpdateRequest, productos: ProductosServiceDep
) -> dict[str, Any]:
    return await productos.actualizar(producto_id, body)


@router.post("/productos/{producto_id}/toggle")
async def toggle(
    producto_id: int, body: ToggleRequest, productos: ProductosServiceDep
) -> dict[str, Any]:
    return await productos.toggle(producto_id, body.habilitado)


@router.post("/productos/{producto_id}/toggle-menu")
async def toggle_menu(
    producto_id: int, body: ToggleMenuRequest, productos: ProductosServiceDep
) -> dict[str, Any]:
    return await productos.toggle_menu(producto_id, body.show_in_menu)


@router.delete("/productos/{producto_id}")
async def eliminar(producto_id: int, productos: ProductosServiceDep) -> dict[str, Any]:
    return await productos.eliminar(producto_id)
