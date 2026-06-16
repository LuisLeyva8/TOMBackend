from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    CancelacionItem,
    CorteCaja,
    Facturacion,
    Inventario,
    Merma,
    MovimientoInventario,
    Negocio,
    Orden,
    OrdenItem,
    Producto,
    RecetaItem,
    Usuario,
)

ESTADOS_VENTA = ["entregado", "completada"]


class ReportesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def ordenes_venta(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = select(Orden.fecha, Orden.total, Orden.metodo_pago, Orden.pagos_detalle).where(
            Orden.fecha >= inicio, Orden.fecha < fin_excl, Orden.estado.in_(ESTADOS_VENTA)
        )
        return list((await self._session.execute(stmt)).all())

    async def productos_top(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        cantidad = func.sum(OrdenItem.cantidad)
        stmt = (
            select(
                Producto.id,
                Producto.nombre,
                cantidad.label("cantidad"),
                Producto.precio,
                func.sum(OrdenItem.cantidad * Producto.precio).label("total"),
            )
            .select_from(Orden)
            .join(OrdenItem, OrdenItem.orden_id == Orden.id)
            .join(Producto, Producto.id == OrdenItem.producto_id)
            .where(
                Orden.fecha >= inicio,
                Orden.fecha < fin_excl,
                Orden.estado.in_(ESTADOS_VENTA),
                OrdenItem.estado.not_in(["cancelado", "cancelada"]),
            )
            .group_by(Producto.id, Producto.nombre, Producto.precio)
            .order_by(cantidad.desc())
            .limit(20)
        )
        return list((await self._session.execute(stmt)).all())

    async def ventas_por_mesero(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        total = func.sum(Orden.total)
        stmt = (
            select(
                Usuario.id.label("mesero_id"),
                Usuario.usuario.label("mesero"),
                func.count(Orden.id).label("num_ordenes"),
                total.label("total"),
            )
            .select_from(Orden)
            .join(Usuario, Usuario.id == Orden.mesero_id)
            .where(Orden.fecha >= inicio, Orden.fecha < fin_excl, Orden.estado.in_(ESTADOS_VENTA))
            .group_by(Usuario.id, Usuario.usuario)
            .order_by(total.desc())
        )
        return list((await self._session.execute(stmt)).all())

    async def ordenes_mesas(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = select(Orden.mesa, Orden.fecha, Orden.fecha_completado, Orden.total).where(
            Orden.fecha >= inicio, Orden.fecha < fin_excl, Orden.estado.in_(ESTADOS_VENTA)
        )
        return list((await self._session.execute(stmt)).all())

    async def mermas(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                Merma.id,
                Merma.cantidad,
                Merma.motivo,
                Merma.costo_perdido,
                Merma.fecha_registro,
                func.coalesce(Producto.nombre, Inventario.nombre, "Desconocido").label(
                    "item_nombre"
                ),
            )
            .join(Producto, Producto.id == Merma.producto_id, isouter=True)
            .join(Inventario, Inventario.id == Merma.inventario_id, isouter=True)
            .where(Merma.fecha_registro >= inicio, Merma.fecha_registro < fin_excl)
        )
        return list((await self._session.execute(stmt)).all())

    async def inventario_valor_total(self) -> Decimal:
        valor = await self._session.scalar(
            select(func.sum(Inventario.cantidad * Inventario.precio_unitario))
        )
        return Decimal(str(valor or 0))

    async def movimientos_valor(
        self, tipo_movimiento: str, inicio: datetime, fin_excl: datetime
    ) -> Decimal:
        stmt = (
            select(func.sum(MovimientoInventario.cantidad * Inventario.precio_unitario))
            .select_from(MovimientoInventario)
            .join(Inventario, Inventario.id == MovimientoInventario.inventario_id)
            .where(
                MovimientoInventario.tipo_movimiento == tipo_movimiento,
                MovimientoInventario.fecha >= inicio,
                MovimientoInventario.fecha < fin_excl,
            )
        )
        return Decimal(str(await self._session.scalar(stmt) or 0))

    async def stock_critico(self) -> list[Row[Any]]:
        stmt = select(
            Inventario.id,
            Inventario.nombre,
            Inventario.cantidad,
            Inventario.stock_minimo,
            Inventario.unidad_medida,
        ).where(Inventario.cantidad <= Inventario.stock_minimo)
        return list((await self._session.execute(stmt)).all())

    async def cancelaciones(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                CancelacionItem.id,
                Producto.nombre.label("producto"),
                CancelacionItem.cantidad,
                CancelacionItem.motivo,
                Usuario.usuario.label("autorizador"),
                CancelacionItem.fecha,
                Producto.precio,
            )
            .select_from(CancelacionItem)
            .join(Producto, Producto.id == CancelacionItem.producto_id)
            .join(Usuario, Usuario.id == CancelacionItem.mesero_id)
            .where(CancelacionItem.fecha >= inicio, CancelacionItem.fecha < fin_excl)
        )
        return list((await self._session.execute(stmt)).all())

    async def cortesias_detalle(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        """Individual courtesy items (price=0 or notes containing 'cortesia')."""
        stmt = (
            select(
                func.coalesce(Producto.nombre, OrdenItem.nombre_libre, "Desconocido").label("producto"),
                OrdenItem.cantidad,
                Usuario.usuario.label("mesero"),
                OrdenItem.notas,
                Orden.fecha,
            )
            .select_from(OrdenItem)
            .join(Orden, Orden.id == OrdenItem.orden_id)
            .join(Usuario, Usuario.id == Orden.mesero_id)
            .outerjoin(Producto, Producto.id == OrdenItem.producto_id)
            .where(
                Orden.fecha >= inicio,
                Orden.fecha < fin_excl,
                or_(
                    OrdenItem.precio_unitario == 0,
                    OrdenItem.notas.ilike("%cortesia%"),
                    OrdenItem.notas.ilike("%cortesía%"),
                ),
            )
            .order_by(Orden.fecha.desc())
        )
        return list((await self._session.execute(stmt)).all())

    async def arqueos_caja(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                CorteCaja.id,
                Usuario.usuario.label("cajero"),
                CorteCaja.fecha,
                CorteCaja.monto_total,
                CorteCaja.monto_real,
                CorteCaja.tipo,
            )
            .select_from(CorteCaja)
            .join(Usuario, Usuario.id == CorteCaja.usuario_id)
            .where(CorteCaja.fecha >= inicio, CorteCaja.fecha < fin_excl)
            .order_by(CorteCaja.fecha.desc())
        )
        return list((await self._session.execute(stmt)).all())

    async def ventas_producto_bc(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                Producto.id,
                Producto.nombre,
                Producto.precio,
                func.sum(OrdenItem.cantidad).label("cantidad_vendida"),
            )
            .select_from(OrdenItem)
            .join(Orden, Orden.id == OrdenItem.orden_id)
            .join(Producto, Producto.id == OrdenItem.producto_id)
            .where(
                Orden.fecha >= inicio,
                Orden.fecha < fin_excl,
                Orden.estado.in_(ESTADOS_VENTA),
                OrdenItem.estado.not_in(["cancelado", "cancelada"]),
            )
            .group_by(Producto.id, Producto.nombre, Producto.precio)
        )
        return list((await self._session.execute(stmt)).all())

    async def costos_receta(self) -> dict[int, Decimal]:
        stmt = (
            select(
                RecetaItem.producto_id,
                func.sum(RecetaItem.cantidad_necesaria * Inventario.precio_unitario),
            )
            .select_from(RecetaItem)
            .join(Inventario, Inventario.id == RecetaItem.inventario_id)
            .group_by(RecetaItem.producto_id)
        )
        return {
            producto_id: Decimal(str(costo or 0))
            for producto_id, costo in (await self._session.execute(stmt)).all()
        }

    async def ticket_promedio(self, inicio: datetime, fin_excl: datetime) -> tuple[Decimal, int]:
        stmt = select(
            func.coalesce(func.sum(Orden.total), 0), func.count(Orden.id)
        ).where(Orden.fecha >= inicio, Orden.fecha < fin_excl, Orden.estado.in_(ESTADOS_VENTA))
        row = (await self._session.execute(stmt)).one()
        return Decimal(str(row[0])), int(row[1])

    async def ordenes_mapa_calor(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = select(Orden.fecha, Orden.total).where(
            Orden.fecha >= inicio, Orden.fecha < fin_excl, Orden.estado.in_(ESTADOS_VENTA)
        )
        return list((await self._session.execute(stmt)).all())

    async def consumo_interno(self, inicio: datetime, fin_excl: datetime) -> list[Row[Any]]:
        stmt = (
            select(
                Orden.id,
                Orden.fecha,
                Orden.mesa,
                Orden.comentarios,
                Orden.total,
                Usuario.usuario,
            )
            .select_from(Orden)
            .join(Usuario, Usuario.id == Orden.mesero_id)
            .where(
                Orden.fecha >= inicio,
                Orden.fecha < fin_excl,
                or_(
                    Orden.mesa.ilike("%personal%"),
                    Orden.mesa.ilike("%staff%"),
                    Orden.comentarios.ilike("%consumo interno%"),
                    Orden.comentarios.ilike("%consumo%"),
                ),
            )
        )
        return list((await self._session.execute(stmt)).all())

    async def get_orden(self, orden_id: int) -> Orden | None:
        return await self._session.get(Orden, orden_id)

    async def marcar_ticket_generado(self, orden_id: int) -> None:
        await self._session.execute(
            update(Orden).where(Orden.id == orden_id).values(ticket_generado=True)
        )

    async def items_ticket(self, orden_id: int) -> list[Row[Any]]:
        stmt = (
            select(
                OrdenItem.id.label("item_id"),
                OrdenItem.cantidad,
                OrdenItem.notas,
                OrdenItem.promo_id,
                OrdenItem.descuento_tipo,
                OrdenItem.descuento_valor,
                OrdenItem.descuento_monto,
                func.coalesce(Producto.nombre, OrdenItem.nombre_libre).label("producto_nombre"),
                func.coalesce(OrdenItem.precio_unitario, Producto.precio).label(
                    "producto_precio"
                ),
            )
            .select_from(OrdenItem)
            .join(Producto, Producto.id == OrdenItem.producto_id, isouter=True)
            .where(OrdenItem.orden_id == orden_id, OrdenItem.estado != "cancelado")
        )
        return list((await self._session.execute(stmt)).all())

    async def modificadores_de_items(self, item_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        from app.repositories.common import modificadores_de_items

        return await modificadores_de_items(self._session, item_ids)

    async def usuario_de_orden(self, mesero_id: int | None) -> str | None:
        if mesero_id is None:
            return None
        return await self._session.scalar(select(Usuario.usuario).where(Usuario.id == mesero_id))

    async def nombre_de_usuario(self, mesero_id: int | None) -> str | None:
        if mesero_id is None:
            return None
        row = await self._session.execute(
            select(Usuario.nombre, Usuario.apellido).where(Usuario.id == mesero_id)
        )
        r = row.first()
        if r is None:
            return None
        nombre = r.nombre or ""
        apellido = r.apellido or ""
        return f"{nombre} {apellido}".strip() or None

    async def first_negocio(self) -> Negocio | None:
        return await self._session.scalar(select(Negocio).limit(1))

    async def factura_activa_de_orden(self, orden_id: int) -> Facturacion | None:
        return await self._session.scalar(
            select(Facturacion)
            .where(Facturacion.orden_id == orden_id, Facturacion.estado == "activo")
            .limit(1)
        )

    async def commit(self) -> None:
        await self._session.commit()
