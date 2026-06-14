from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import (
    Facturacion,
    HistorialOrdenesEliminadas,
    Mesa,
    Orden,
    OrdenItem,
    Producto,
    Usuario,
)
from app.models.usuarios import SesionEmpleado


class DashboardRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ordenes_pendientes(self, desde: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                Orden.id,
                Orden.mesa,
                Orden.fecha,
                Orden.estado,
                Usuario.usuario.label("mesero_nombre"),
            )
            .join(Usuario, Orden.mesero_id == Usuario.id, isouter=True)
            .where(Orden.estado.not_in(["cancelada", "completada"]), Orden.fecha >= desde)
            .order_by(Orden.fecha.desc())
            .limit(10)
        )
        return list((await self._session.execute(stmt)).all())

    async def ordenes_recientes(self) -> list[Row[Any]]:
        stmt = (
            select(
                Orden.id,
                Orden.mesa,
                Orden.fecha,
                Orden.estado,
                Orden.total,
                Usuario.usuario.label("mesero_nombre"),
            )
            .join(Usuario, Orden.mesero_id == Usuario.id, isouter=True)
            .order_by(Orden.fecha.desc())
            .limit(10)
        )
        return list((await self._session.execute(stmt)).all())

    async def mesas(self) -> list[Mesa]:
        return list((await self._session.scalars(select(Mesa).order_by(Mesa.numero))).all())

    async def meseros(self) -> list[Row[Any]]:
        stmt = select(Usuario.id, Usuario.usuario).where(Usuario.categoria_id == 2)
        return list((await self._session.execute(stmt)).all())

    async def sesiones_activas_ids(self) -> set[int]:
        """Returns user IDs with an open session and heartbeat within the last 10 minutes."""
        umbral = now_mx() - timedelta(minutes=10)
        stmt = select(SesionEmpleado.usuario_id).where(
            SesionEmpleado.estado == "abierta",
            SesionEmpleado.ultimo_latido >= umbral,
        )
        rows = (await self._session.execute(stmt)).all()
        return {row[0] for row in rows}

    async def conteo_ordenes_por_mesero(self, inicio: datetime, fin_excl: datetime) -> dict[int, int]:
        stmt = (
            select(Orden.mesero_id, func.count(Orden.id))
            .where(Orden.fecha >= inicio, Orden.fecha < fin_excl)
            .group_by(Orden.mesero_id)
        )
        return {mesero_id: total for mesero_id, total in (await self._session.execute(stmt)).all()}

    async def ventas_preservadas(self, inicio: datetime, fin_excl: datetime) -> tuple[Decimal, int]:
        stmt = select(
            func.coalesce(func.sum(HistorialOrdenesEliminadas.ventas_preservadas), 0),
            func.count(),
        ).where(
            HistorialOrdenesEliminadas.fecha_eliminacion >= inicio,
            HistorialOrdenesEliminadas.fecha_eliminacion < fin_excl,
        )
        row = (await self._session.execute(stmt)).one()
        return Decimal(str(row[0])), int(row[1])

    def _ordenes_pagadas_filtros(self, inicio: datetime, fin_excl: datetime) -> list[Any]:
        return [
            Orden.fecha >= inicio,
            Orden.fecha < fin_excl,
            Orden.estado.in_(["entregado", "completada"]),
            Facturacion.metodo_pago.is_not(None),
            Facturacion.metodo_pago != "",
        ]

    async def ventas_por_categoria(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        total_expr = func.coalesce(func.sum(OrdenItem.cantidad * Producto.precio), 0)
        stmt = (
            select(
                Producto.categoria,
                func.count(OrdenItem.id).label("cantidad_productos"),
                total_expr.label("total_ventas"),
            )
            .select_from(Orden)
            .join(Facturacion, Facturacion.orden_id == Orden.id)
            .join(OrdenItem, OrdenItem.orden_id == Orden.id)
            .join(Producto, Producto.id == OrdenItem.producto_id)
            .where(
                *self._ordenes_pagadas_filtros(inicio, fin_excl),
                Producto.categoria.is_not(None),
                Producto.categoria != "",
            )
            .group_by(Producto.categoria)
            .order_by(total_expr.desc())
        )
        return list((await self._session.execute(stmt)).all())

    async def ordenes_completadas(self, inicio: datetime, fin_excl: datetime) -> int:
        stmt = (
            select(func.count(func.distinct(Orden.id)))
            .select_from(Orden)
            .join(Facturacion, Facturacion.orden_id == Orden.id)
            .where(*self._ordenes_pagadas_filtros(inicio, fin_excl))
        )
        return int(await self._session.scalar(stmt) or 0)

    async def ventas_ultima_hora(
        self, inicio: datetime, fin_excl: datetime, hace_una_hora: datetime
    ) -> Decimal:
        stmt = (
            select(func.coalesce(func.sum(OrdenItem.cantidad * Producto.precio), 0))
            .select_from(Orden)
            .join(Facturacion, Facturacion.orden_id == Orden.id)
            .join(OrdenItem, OrdenItem.orden_id == Orden.id)
            .join(Producto, Producto.id == OrdenItem.producto_id)
            .where(*self._ordenes_pagadas_filtros(inicio, fin_excl), Orden.fecha >= hace_una_hora)
        )
        return Decimal(str(await self._session.scalar(stmt) or 0))

    async def totales_por_metodo_pago(
        self, inicio: datetime, fin_excl: datetime
    ) -> dict[str, Decimal]:
        sq = (
            select(
                Orden.id.label("orden_id"),
                Facturacion.metodo_pago.label("metodo_pago"),
                Orden.total.label("total"),
            )
            .join(Facturacion, Facturacion.orden_id == Orden.id)
            .where(*self._ordenes_pagadas_filtros(inicio, fin_excl))
            .distinct()
            .subquery()
        )
        stmt = select(sq.c.metodo_pago, func.sum(sq.c.total)).group_by(sq.c.metodo_pago)
        return {
            metodo: Decimal(str(total))
            for metodo, total in (await self._session.execute(stmt)).all()
        }

    async def productos_populares(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        veces = func.count(OrdenItem.id)
        cantidad = func.sum(OrdenItem.cantidad)
        stmt = (
            select(
                Producto.nombre.label("producto"),
                veces.label("veces_ordenado"),
                cantidad.label("cantidad_total"),
            )
            .select_from(OrdenItem)
            .join(Producto, Producto.id == OrdenItem.producto_id)
            .join(Orden, Orden.id == OrdenItem.orden_id)
            .join(Facturacion, Facturacion.orden_id == Orden.id)
            .where(*self._ordenes_pagadas_filtros(inicio, fin_excl))
            .group_by(Producto.id, Producto.nombre)
            .order_by(veces.desc(), cantidad.desc())
            .limit(10)
        )
        return list((await self._session.execute(stmt)).all())
