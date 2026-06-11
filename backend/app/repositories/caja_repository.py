import json
from datetime import date
from typing import Any

from sqlalchemy import Select, and_, false, func, select, update
from sqlalchemy.engine import Row
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx
from app.models import (
    CorteCajero,
    Facturacion,
    LogActividad,
    Orden,
    OrdenItem,
    Producto,
    Usuario,
)

_ESTADOS_PAGADAS = ("completada", "pagada")
_ESTADOS_CANCELADAS = ("cancelado", "cancelada")


class CajaRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def _count(self, stmt: Select[Any]) -> int:
        total = await self._session.scalar(select(func.count()).select_from(stmt.subquery()))
        return int(total or 0)

    async def max_orden_id(self) -> int:
        maximo = await self._session.scalar(select(func.max(Orden.id)))
        return int(maximo or 0)

    def log_actividad(self, user_id: int, accion: str, detalles: Any, ip: str | None) -> None:
        self._session.add(
            LogActividad(
                user_id=user_id,
                accion=accion,
                detalles=detalles if isinstance(detalles, str) else json.dumps(detalles, ensure_ascii=False),
                ip=ip,
                fecha=now_mx(),
            )
        )

    @staticmethod
    def _condiciones_pagadas(
        orden_id: int, fecha: str, mesa: str, mesero_id: int | None
    ) -> list[Any]:
        conds: list[Any] = [Orden.estado.in_(_ESTADOS_PAGADAS)]
        if orden_id > 0:
            conds.append(Orden.id == orden_id)
        else:
            if fecha:
                conds.append(func.date(Orden.fecha) == fecha)
            if mesa:
                conds.append(Orden.mesa == mesa)
            if mesero_id is not None:
                conds.append(Orden.mesero_id == mesero_id)
        return conds

    async def ordenes_pagadas(
        self,
        *,
        orden_id: int,
        fecha: str,
        mesa: str,
        mesero_id: int | None,
        limit: int,
        page: int,
    ) -> tuple[list[Row[Any]], int]:
        stmt = (
            select(
                Orden.id.label("orden_id"),
                Orden.mesa,
                Orden.fecha,
                Usuario.usuario.label("mesero_usuario"),
                Orden.total,
                Orden.estado,
                func.coalesce(Facturacion.metodo_pago, "").label("metodo_pago"),
            )
            .join(Usuario, Orden.mesero_id == Usuario.id)
            .outerjoin(
                Facturacion,
                and_(Facturacion.orden_id == Orden.id, Facturacion.estado == "activo"),
            )
            .where(*self._condiciones_pagadas(orden_id, fecha, mesa, mesero_id))
        )
        total = await self._count(stmt)
        rows = (
            await self._session.execute(
                stmt.order_by(Orden.fecha.desc()).limit(limit).offset(max(page - 1, 0) * limit)
            )
        ).all()
        return list(rows), total

    async def totales_pagadas(
        self, *, orden_id: int, fecha: str, mesa: str, mesero_id: int | None
    ) -> tuple[float, float, float]:
        base = (
            select(func.coalesce(func.sum(Orden.total), 0))
            .select_from(Orden)
            .outerjoin(
                Facturacion,
                and_(Facturacion.orden_id == Orden.id, Facturacion.estado == "activo"),
            )
            .where(*self._condiciones_pagadas(orden_id, fecha, mesa, mesero_id))
        )
        ventas = float(await self._session.scalar(base) or 0)
        efectivo = float(
            await self._session.scalar(base.where(Facturacion.metodo_pago.in_(("01", "efectivo")))) or 0
        )
        tarjeta = float(
            await self._session.scalar(base.where(Facturacion.metodo_pago.in_(("04", "tarjeta")))) or 0
        )
        return ventas, efectivo, tarjeta

    async def ordenes_canceladas(
        self, *, fecha: str, limit: int, page: int
    ) -> tuple[list[Row[Any]], int]:
        stmt = (
            select(
                Orden.id.label("orden_id"),
                Orden.mesa,
                Orden.fecha,
                Usuario.usuario.label("mesero_usuario"),
                Orden.estado,
                Orden.comentarios,
                Orden.total,
            )
            .join(Usuario, Orden.mesero_id == Usuario.id)
            .where(Orden.estado.in_(_ESTADOS_CANCELADAS), func.date(Orden.fecha) == fecha)
        )
        total = await self._count(stmt)
        rows = (
            await self._session.execute(
                stmt.order_by(Orden.fecha.desc()).limit(limit).offset(max(page - 1, 0) * limit)
            )
        ).all()
        return list(rows), total

    async def cortes_del_dia(
        self, *, fecha: date | None, limit: int, page: int
    ) -> tuple[list[CorteCajero], int]:
        cond = CorteCajero.fecha_corte == fecha if fecha is not None else false()
        stmt = select(CorteCajero).where(cond)
        total = await self._count(stmt)
        items = (
            await self._session.scalars(
                stmt.order_by(CorteCajero.hora_corte.desc()).limit(limit).offset(max(page - 1, 0) * limit)
            )
        ).all()
        return list(items), total

    async def fechas_con_ordenes(self) -> list[Any]:
        rows = await self._session.scalars(
            select(func.date(Orden.fecha)).distinct().order_by(func.date(Orden.fecha).desc())
        )
        return list(rows)

    async def meseros_con_ordenes(self) -> list[Row[Any]]:
        rows = (
            await self._session.execute(
                select(Usuario.id, Usuario.usuario)
                .join(Orden, Usuario.id == Orden.mesero_id)
                .distinct()
                .order_by(Usuario.usuario)
            )
        ).all()
        return list(rows)

    async def ordenes_para_corte(
        self, *, fecha_corte: str, orden_inicio: int, por_fecha: bool
    ) -> list[Row[Any]]:
        stmt = (
            select(
                Orden.id,
                Orden.mesa,
                Orden.fecha,
                Usuario.usuario.label("mesero"),
                Orden.total,
                Orden.estado,
                Orden.comentarios.label("motivo_cancelacion"),
            )
            .join(Usuario, Orden.mesero_id == Usuario.id)
        )
        if por_fecha:
            stmt = stmt.where(func.date(Orden.fecha) == fecha_corte)
        else:
            stmt = stmt.where(Orden.id > orden_inicio)
        rows = (await self._session.execute(stmt.order_by(Orden.id.asc()))).all()
        return list(rows)

    async def metodos_pago_por_orden(self, orden_ids: list[int]) -> dict[int, list[str]]:
        if not orden_ids:
            return {}
        rows = (
            await self._session.execute(
                select(Facturacion.orden_id, func.coalesce(Facturacion.metodo_pago, ""))
                .where(Facturacion.orden_id.in_(orden_ids))
                .order_by(Facturacion.id)
            )
        ).all()
        agrupados: dict[int, list[str]] = {}
        for orden_id, metodo in rows:
            agrupados.setdefault(orden_id, []).append(metodo)
        return agrupados

    async def insertar_corte(
        self,
        *,
        tipo: str,
        fecha_corte: date,
        usuario: str,
        monto_total: float,
        ordenes: int,
        detalles: list[str],
    ) -> CorteCajero:
        corte = CorteCajero(
            tipo=tipo,
            fecha_corte=fecha_corte,
            hora_corte=now_mx(),
            usuario=usuario,
            monto_total=monto_total,
            ordenes=ordenes,
            detalles=detalles,
        )
        self._session.add(corte)
        await self._session.flush()
        return corte

    async def get_corte(self, corte_id: int) -> CorteCajero | None:
        return await self._session.get(CorteCajero, corte_id)

    async def factura_por_token(self, token: str) -> Row[Any] | None:
        return (
            await self._session.execute(
                select(
                    Facturacion,
                    Orden.mesa,
                    Orden.estado.label("orden_estado"),
                    Orden.total.label("orden_total"),
                    Orden.fecha.label("orden_fecha"),
                    Usuario.usuario.label("mesero_nombre"),
                )
                .outerjoin(Orden, Facturacion.orden_id == Orden.id)
                .outerjoin(Usuario, Orden.mesero_id == Usuario.id)
                .where(Facturacion.token == token)
            )
        ).first()

    async def items_con_producto(self, orden_id: int) -> list[Row[Any]]:
        rows = (
            await self._session.execute(
                select(
                    OrdenItem,
                    Producto.nombre.label("producto_nombre"),
                    Producto.precio.label("producto_precio"),
                )
                .join(Producto, OrdenItem.producto_id == Producto.id)
                .where(OrdenItem.orden_id == orden_id)
            )
        ).all()
        return list(rows)

    async def facturas_de_orden(self, orden_id: int) -> list[Facturacion]:
        rows = await self._session.scalars(
            select(Facturacion)
            .where(Facturacion.orden_id == orden_id)
            .order_by(Facturacion.fecha_creacion.desc())
        )
        return list(rows)

    async def factura_activa(self, orden_id: int) -> Facturacion | None:
        return await self._session.scalar(
            select(Facturacion)
            .where(Facturacion.orden_id == orden_id, Facturacion.estado == "activo")
            .order_by(Facturacion.id.asc())
            .limit(1)
        )

    async def descartar_facturas_activas(self, orden_id: int) -> None:
        await self._session.execute(
            update(Facturacion)
            .where(Facturacion.orden_id == orden_id, Facturacion.estado == "activo")
            .values(estado="descartado")
        )

    def agregar_factura(self, factura: Facturacion) -> None:
        self._session.add(factura)

    async def actualizar_factura(self, factura_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Facturacion).where(Facturacion.id == factura_id).values(**valores)
        )

    async def set_qr(self, factura_id: int, status: int) -> None:
        await self._session.execute(
            update(Facturacion).where(Facturacion.id == factura_id).values(qr_enabled=status)
        )

    async def admin_por_usuario(self, usuario: str) -> Usuario | None:
        return await self._session.scalar(
            select(Usuario).where(Usuario.usuario == usuario, Usuario.categoria_id == 1)
        )

    async def commit(self) -> None:
        await self._session.commit()
