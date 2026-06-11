from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, delete, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Inventario, MovimientoInventario, Usuario


class InventarioRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def listar(
        self, buscar: str | None, categoria: str | None, stock_critico: bool
    ) -> Sequence[Inventario]:
        query = select(Inventario)
        if buscar:
            like = f"%{buscar}%"
            query = query.where(
                or_(
                    Inventario.nombre.like(like),
                    Inventario.codigo.like(like),
                    Inventario.proveedor.like(like),
                )
            )
        if categoria:
            query = query.where(Inventario.categoria == categoria)
        if stock_critico:
            query = query.where(Inventario.cantidad <= Inventario.stock_minimo)
        result = await self._session.scalars(query.order_by(Inventario.nombre))
        return result.all()

    async def stats_rows(self) -> Sequence[Row[tuple[Decimal, Decimal, Decimal]]]:
        result = await self._session.execute(
            select(Inventario.cantidad, Inventario.precio_unitario, Inventario.stock_minimo)
        )
        return result.all()

    async def categorias(self) -> list[str]:
        result = await self._session.scalars(
            select(Inventario.categoria).distinct().order_by(Inventario.categoria)
        )
        return [c for c in result.all() if c]

    async def get(self, inventario_id: int) -> Inventario | None:
        return await self._session.get(Inventario, inventario_id)

    async def historial(self, inventario_id: int) -> Sequence[Row[tuple[MovimientoInventario, str]]]:
        result = await self._session.execute(
            select(MovimientoInventario, Usuario.nombre)
            .join(Usuario, MovimientoInventario.usuario_id == Usuario.id)
            .where(MovimientoInventario.inventario_id == inventario_id)
            .order_by(MovimientoInventario.fecha.desc())
        )
        return result.all()

    async def crear(self, values: dict[str, Any]) -> Inventario:
        item = Inventario(**values)
        self._session.add(item)
        await self._session.flush()
        return item

    async def actualizar(self, inventario_id: int, values: dict[str, Any]) -> None:
        if values:
            await self._session.execute(
                update(Inventario).where(Inventario.id == inventario_id).values(**values)
            )

    async def eliminar(self, inventario_id: int) -> None:
        await self._session.execute(delete(Inventario).where(Inventario.id == inventario_id))

    def agregar_movimiento(self, movimiento: MovimientoInventario) -> None:
        self._session.add(movimiento)

    async def commit(self) -> None:
        await self._session.commit()

    async def refresh(self, item: Inventario) -> None:
        await self._session.refresh(item)
