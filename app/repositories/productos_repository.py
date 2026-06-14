from collections.abc import Sequence
from typing import Any

from sqlalchemy import Row, delete, exists, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import OrdenItem, Producto


class ProductosRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_all(self) -> Sequence[Row[Any]]:
        stmt = (
            select(
                Producto.id,
                Producto.nombre,
                Producto.descripcion,
                Producto.precio,
                Producto.categoria,
                Producto.imagen,
                Producto.habilitado,
                Producto.show_in_menu,
            )
            .order_by(Producto.categoria, Producto.nombre)
        )
        result = await self._session.execute(stmt)
        return result.all()

    async def create(self, valores: dict[str, Any]) -> int:
        producto = Producto(**valores)
        self._session.add(producto)
        await self._session.flush()
        return producto.id

    async def update(self, producto_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Producto).where(Producto.id == producto_id).values(**valores)
        )

    async def has_orders(self, producto_id: int) -> bool:
        stmt = select(exists().where(OrdenItem.producto_id == producto_id))
        result = await self._session.execute(stmt)
        return result.scalar_one()

    async def delete(self, producto_id: int) -> None:
        await self._session.execute(delete(Producto).where(Producto.id == producto_id))

    async def commit(self) -> None:
        await self._session.commit()
