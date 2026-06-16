import json
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx, today_mx
from app.models import CancelacionItem, LogActividad, Mesa, Orden, OrdenItem, Producto, Usuario
from app.repositories.common import modificadores_de_items


class CocinaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def contar_por_estado(self, estado: str) -> int:
        return (
            await self._session.scalar(
                select(func.count()).select_from(Orden).where(Orden.estado == estado)
            )
        ) or 0

    async def contar_listas_hoy(self) -> int:
        return (
            await self._session.scalar(
                select(func.count())
                .select_from(Orden)
                .where(
                    Orden.estado == "listo",
                    func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
                )
            )
        ) or 0

    async def ordenes_en_cocina(self) -> Sequence[Row[Any]]:
        return (
            await self._session.execute(
                select(
                    Orden.id,
                    Orden.mesa,
                    Orden.fecha,
                    Usuario.usuario.label("mesero"),
                    Orden.estado,
                    Orden.comentarios,
                )
                .join(Usuario, Orden.mesero_id == Usuario.id)
                .where(Orden.estado.in_(["pendiente", "preparacion", "preparando"]))
                .order_by(Orden.fecha.asc())
            )
        ).all()

    async def items_de_ordenes(self, orden_ids: list[int]) -> Sequence[Row[Any]]:
        return (
            await self._session.execute(
                select(
                    OrdenItem.id.label("item_id"),
                    OrdenItem.orden_id,
                    func.coalesce(Producto.id, OrdenItem.promo_id).label("producto_id"),
                    OrdenItem.cantidad,
                    OrdenItem.estado.label("item_estado"),
                    OrdenItem.notas,
                    func.coalesce(Producto.nombre, OrdenItem.nombre_libre).label("nombre"),
                    func.coalesce(
                        OrdenItem.precio_unitario, Producto.precio, OrdenItem.precio_libre
                    ).label("precio"),
                )
                .join(Producto, OrdenItem.producto_id == Producto.id, isouter=True)
                .where(
                    OrdenItem.orden_id.in_(orden_ids),
                    OrdenItem.estado.notin_(["cancelado", "entregado"]),
                )
            )
        ).all()

    async def modificadores_de_items(self, item_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        return await modificadores_de_items(self._session, item_ids)

    async def lock_orden(self, orden_id: int) -> Orden | None:
        return await self._session.scalar(
            select(Orden).where(Orden.id == orden_id).with_for_update()
        )

    async def set_estado_orden(self, orden_id: int, estado: str) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(estado=estado)
            .execution_options(synchronize_session=False)
        )

    async def marcar_items_listos_de_orden(self, orden_id: int) -> None:
        # Paridad con el PHP: excluye 'cancelada' (no 'cancelado', que es el valor
        # que realmente usan los items cancelados en otros endpoints).
        await self._session.execute(
            update(OrdenItem)
            .where(
                OrdenItem.orden_id == orden_id,
                OrdenItem.estado.notin_(["entregado", "cancelada", "listo"]),
            )
            .values(estado="listo", fecha_preparado=now_mx())
            .execution_options(synchronize_session=False)
        )

    async def contar_otras_activas(self, mesa: str, orden_id: int) -> int:
        return (
            await self._session.scalar(
                select(func.count())
                .select_from(Orden)
                .where(
                    Orden.mesa == mesa,
                    Orden.id != orden_id,
                    Orden.estado.notin_(["entregado", "cancelada", "cancelado", "completada"]),
                )
            )
        ) or 0

    async def liberar_mesa_por_numero(self, numero: int) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.numero == numero)
            .values(estado="libre", mesero_id=None)
            .execution_options(synchronize_session=False)
        )

    async def get_producto(self, producto_id: int) -> Producto | None:
        return await self._session.get(Producto, producto_id)

    async def cantidad_activa_de_producto(self, orden_id: int, producto_id: int) -> int:
        return int(
            (
                await self._session.scalar(
                    select(func.coalesce(func.sum(OrdenItem.cantidad), 0)).where(
                        OrdenItem.orden_id == orden_id,
                        OrdenItem.producto_id == producto_id,
                        OrdenItem.estado != "cancelado",
                    )
                )
            )
            or 0
        )

    async def actualizar_total_comentarios(
        self, orden_id: int, total: Decimal, comentarios: str
    ) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(total=total, comentarios=comentarios)
            .execution_options(synchronize_session=False)
        )

    async def eliminar_items_de_producto(self, orden_id: int, producto_id: int) -> None:
        await self._session.execute(
            delete(OrdenItem)
            .where(OrdenItem.orden_id == orden_id, OrdenItem.producto_id == producto_id)
            .execution_options(synchronize_session=False)
        )

    def insertar_cancelacion(
        self,
        orden_id: int,
        producto_id: int,
        mesero_id: int,
        cantidad: int,
        motivo: str,
        comentarios: str | None,
    ) -> None:
        self._session.add(
            CancelacionItem(
                orden_id=orden_id,
                producto_id=producto_id,
                mesero_id=mesero_id,
                cantidad=cantidad,
                motivo=motivo,
                comentarios=comentarios,
                fecha=now_mx(),
            )
        )

    async def items_marcables(self, orden_id: int, item_ids: list[int]) -> Sequence[OrdenItem]:
        return (
            (
                await self._session.execute(
                    select(OrdenItem).where(
                        OrdenItem.orden_id == orden_id,
                        OrdenItem.id.in_(item_ids),
                        OrdenItem.estado.notin_(["listo", "entregado", "cancelado"]),
                    )
                )
            )
            .scalars()
            .all()
        )

    async def set_estado_items(self, item_ids: list[int], estado: str) -> None:
        vals: dict = {"estado": estado}
        if estado == "listo":
            vals["fecha_preparado"] = now_mx()
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id.in_(item_ids))
            .values(**vals)
            .execution_options(synchronize_session=False)
        )

    async def nombre_producto(self, producto_id: int) -> str | None:
        return await self._session.scalar(
            select(Producto.nombre).where(Producto.id == producto_id)
        )

    async def actualizar_comentarios(self, orden_id: int, comentarios: str) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(comentarios=comentarios)
            .execution_options(synchronize_session=False)
        )

    async def contar_items_no_terminados(self, orden_id: int) -> int:
        return (
            await self._session.scalar(
                select(func.count())
                .select_from(OrdenItem)
                .where(
                    OrdenItem.orden_id == orden_id,
                    OrdenItem.estado.notin_(["listo", "entregado", "cancelado"]),
                )
            )
        ) or 0

    async def revertir_item(self, orden_id: int, item_id: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id == item_id, OrdenItem.orden_id == orden_id)
            .values(estado="preparacion")
            .execution_options(synchronize_session=False)
        )

    def log_actividad(self, user_id: int, accion: str, detalles: Any, ip: str | None) -> None:
        self._session.add(
            LogActividad(
                user_id=user_id,
                accion=accion,
                detalles=detalles if isinstance(detalles, str) else json.dumps(detalles, separators=(",", ":")),
                ip=ip,
                fecha=now_mx(),
            )
        )

    async def commit(self) -> None:
        await self._session.commit()
