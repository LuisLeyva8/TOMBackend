from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import money
from app.domain.exceptions import BusinessRuleError
from app.repositories.productos_repository import ProductosRepository
from app.schemas.productos import ProductoCreateRequest, ProductoUpdateRequest


class ProductosService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ProductosRepository(session)

    async def listar(self) -> dict[str, Any]:
        rows = await self._repo.list_all()
        productos = [
            {
                "id": row.id,
                "nombre": row.nombre,
                "descripcion": row.descripcion,
                "precio": money(row.precio),
                "categoria": row.categoria,
                "imagen": row.imagen,
                "habilitado": row.habilitado,
                "show_in_menu": row.show_in_menu,
            }
            for row in rows
        ]
        categorias: list[str] = []
        categorias_lower: set[str] = set()
        for row in rows:
            if row.categoria and row.categoria.lower() not in categorias_lower:
                categorias.append(row.categoria)
                categorias_lower.add(row.categoria.lower())
        return {"error": False, "productos": productos, "categorias": categorias}

    async def crear(self, body: ProductoCreateRequest) -> dict[str, Any]:
        producto_id = await self._repo.create(
            {
                "nombre": body.nombre,
                "descripcion": body.descripcion if body.descripcion is not None else "",
                "precio": body.precio,
                "categoria": body.categoria,
                "imagen": body.imagen,
                "habilitado": 1,
                "show_in_menu": True,
            }
        )
        await self._repo.commit()
        return {"error": False, "message": "Producto creado.", "id": producto_id}

    async def actualizar(self, producto_id: int, body: ProductoUpdateRequest) -> dict[str, Any]:
        valores: dict[str, Any] = {
            "nombre": body.nombre,
            "descripcion": body.descripcion if body.descripcion is not None else "",
            "precio": body.precio,
            "categoria": body.categoria,
        }
        if body.imagen_enviada():
            valores["imagen"] = body.imagen
        if body.quiere_remover_imagen():
            valores["imagen"] = None
        await self._repo.update(producto_id, valores)
        await self._repo.commit()
        return {"error": False, "message": "Producto actualizado."}

    async def toggle(self, producto_id: int, habilitado: int) -> dict[str, Any]:
        await self._repo.update(producto_id, {"habilitado": habilitado})
        await self._repo.commit()
        return {"error": False, "message": "Estado del producto actualizado."}

    async def toggle_menu(self, producto_id: int, show_in_menu: int) -> dict[str, Any]:
        await self._repo.update(producto_id, {"show_in_menu": bool(show_in_menu)})
        await self._repo.commit()
        return {"error": False, "message": "Estado en menú actualizado."}

    async def eliminar(self, producto_id: int) -> dict[str, Any]:
        if await self._repo.has_orders(producto_id):
            raise BusinessRuleError(
                "No se puede eliminar el producto porque tiene órdenes registradas.",
                body={"error": True, "message": "No se puede eliminar el producto porque tiene órdenes registradas."},
            )
        await self._repo.delete(producto_id)
        await self._repo.commit()
        return {"error": False, "message": "Producto eliminado."}
