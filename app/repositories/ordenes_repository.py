import json
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, String, cast, delete, distinct, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx, today_mx
from app.models import (
    CancelacionItem,
    DescuentoAplicado,
    Facturacion,
    GrupoModificador,
    HistorialOrden,
    LogActividad,
    Mesa,
    MetodoPago,
    MovimientoItemMesa,
    Negocio,
    Orden,
    OrdenItem,
    OrdenItemModificador,
    Producto,
    Promocion,
    Reservacion,
    Usuario,
)
from app.repositories.common import modificadores_de_items

ESTADOS_ACTIVOS = ["pendiente", "preparacion", "preparando", "listo", "entregado", "por_pagar", "precuenta", "pago_capturado"]
ESTADOS_TERMINALES = ["completada", "cancelada", "cancelado"]


class OrdenesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def listar(
        self,
        *,
        mesero_id: int | None,
        fecha: str | None,
        mesa: str | None,
        estado: str | None,
        solo_propio: bool,
        limpiar_historial_at: Any,
        limit: int,
        offset: int,
    ) -> tuple[list[Row[Any]], int]:
        stmt = (
            select(
                Orden.id,
                Orden.mesa,
                Orden.estado,
                Orden.total,
                Orden.fecha,
                Orden.comentarios,
                Orden.mesero_id,
                Usuario.usuario.label("mesero_usuario"),
                func.count(distinct(OrdenItem.id)).label("items_count"),
            )
            .outerjoin(Usuario, Orden.mesero_id == Usuario.id)
            .outerjoin(OrdenItem, OrdenItem.orden_id == Orden.id)
            .group_by(Orden.id)
            .order_by(Orden.fecha.desc())
        )

        if solo_propio:
            stmt = stmt.where(Orden.mesero_id == mesero_id)
            if limpiar_historial_at:
                stmt = stmt.where(
                    or_(
                        Orden.estado.notin_(["completada", "cancelada"]),
                        Orden.fecha > limpiar_historial_at,
                    )
                )
        elif mesero_id:
            stmt = stmt.where(Orden.mesero_id == mesero_id)

        if fecha:
            stmt = stmt.where(func.date(Orden.fecha) == fecha)
        else:
            from datetime import timedelta
            hace_30 = now_mx().replace(tzinfo=None) - timedelta(days=30)
            # Only apply 30-day default when no filters at all
            if not mesa and not estado and not mesero_id:
                stmt = stmt.where(Orden.fecha >= hace_30)

        if mesa:
            stmt = stmt.where(Orden.mesa == mesa)
        if estado:
            stmt = stmt.where(Orden.estado == estado)

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(await self._session.scalar(count_stmt) or 0)
        rows = list((await self._session.execute(stmt.limit(limit).offset(offset))).all())
        return rows, total

    async def ordenes_activas_hoy(self, solo_mesero_id: int | None) -> list[Row[Any]]:
        stmt = (
            select(
                Orden.id,
                Orden.mesa,
                Orden.estado,
                Orden.total,
                Orden.fecha,
                Orden.comentarios,
                Orden.mesero_id,
                Usuario.usuario.label("mesero_usuario"),
                func.count(distinct(OrdenItem.id)).label("items_count"),
            )
            .outerjoin(Usuario, Orden.mesero_id == Usuario.id)
            .outerjoin(OrdenItem, OrdenItem.orden_id == Orden.id)
            .where(
                Orden.estado.in_(ESTADOS_ACTIVOS),
                func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
            )
            .group_by(Orden.id)
            .order_by(Orden.fecha.desc())
        )
        if solo_mesero_id:
            stmt = stmt.where(Orden.mesero_id == solo_mesero_id)
        return list((await self._session.execute(stmt)).all())

    async def mesas_con_ordenes(self) -> tuple[list[Row[Any]], list[Mesa], str]:
        mesas = list((await self._session.execute(select(Mesa).order_by(Mesa.numero))).scalars().all())
        negocio = await self._session.scalar(select(Negocio).limit(1))
        tipo = negocio.tipo_asignacion_mesas if negocio and negocio.tipo_asignacion_mesas else "estatica"

        ordenes_rows = list(
            (
                await self._session.execute(
                    select(
                        Orden.id,
                        Orden.mesa,
                        Orden.estado,
                        Orden.total,
                        Orden.fecha,
                        Orden.comentarios,
                        Orden.mesero_id,
                    )
                    .where(
                        Orden.estado.in_(ESTADOS_ACTIVOS),
                        func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
                    )
                    .order_by(Orden.fecha.desc())
                )
            ).all()
        )
        # items_listos per orden
        if ordenes_rows:
            ids = [r.id for r in ordenes_rows]
            listas_rows = list(
                (
                    await self._session.execute(
                        select(OrdenItem.orden_id, func.count().label("c"))
                        .where(OrdenItem.orden_id.in_(ids), OrdenItem.estado == "listo")
                        .group_by(OrdenItem.orden_id)
                    )
                ).all()
            )
            listas_map = {r.orden_id: r.c for r in listas_rows}
        else:
            listas_map = {}

        class _OrdenActiva:
            def __init__(self, row: Row[Any], items_listos: int) -> None:
                self.orden_id = int(row.id)
                self.mesero_id = row.mesero_id
                self.estado = row.estado
                self.total = float(row.total)
                self.fecha = row.fecha
                self.comentarios = row.comentarios or ""
                self.items_listos = items_listos

        activas: dict[str, _OrdenActiva] = {}
        for r in ordenes_rows:
            key = str(r.mesa).split(",")[0].strip()
            if key not in activas:
                activas[key] = _OrdenActiva(r, listas_map.get(r.id, 0))

        return activas, mesas, tipo  # type: ignore[return-value]

    async def get_orden(self, orden_id: int) -> Orden | None:
        return await self._session.scalar(
            select(Orden).where(Orden.id == orden_id)
        )

    async def get_orden_con_items(self, orden_id: int) -> Orden | None:
        return await self._session.scalar(
            select(Orden).where(Orden.id == orden_id)
        )

    async def lock_orden(self, orden_id: int) -> Orden | None:
        return await self._session.scalar(
            select(Orden).where(Orden.id == orden_id).with_for_update()
        )

    async def get_producto(self, producto_id: int) -> Producto | None:
        return await self._session.get(Producto, producto_id)

    async def get_promo(self, promo_id: int) -> Promocion | None:
        return await self._session.scalar(
            select(Promocion).where(Promocion.id == promo_id, Promocion.estado == "aprobada")
        )

    async def productos_habilitados(self) -> list[Row[Any]]:
        return list(
            (
                await self._session.execute(
                    select(
                        Producto.id,
                        Producto.nombre,
                        Producto.descripcion,
                        Producto.precio,
                        Producto.categoria,
                        Producto.imagen,
                        Producto.habilitado,
                    )
                    .where(Producto.habilitado == 1)
                    .order_by(Producto.categoria, Producto.nombre)
                )
            ).all()
        )

    async def metodos_pago(self) -> list[Row[Any]]:
        rows = list(
            (
                await self._session.execute(
                    select(MetodoPago.id, MetodoPago.nombre, MetodoPago.icono)
                    .where(MetodoPago.activo == True)  # noqa: E712
                    .order_by(MetodoPago.orden)
                )
            ).all()
        )
        return rows

    async def items_de_orden(self, orden_id: int) -> list[Row[Any]]:
        return list(
            (
                await self._session.execute(
                    select(
                        OrdenItem.id,
                        OrdenItem.orden_id,
                        OrdenItem.producto_id,
                        OrdenItem.promo_id,
                        OrdenItem.cantidad,
                        OrdenItem.precio_unitario,
                        OrdenItem.nombre_libre,
                        OrdenItem.precio_libre,
                        OrdenItem.notas,
                        OrdenItem.estado,
                        OrdenItem.motivo_rechazo,
                        OrdenItem.descuento_tipo,
                        OrdenItem.descuento_valor,
                        OrdenItem.descuento_monto,
                        Producto.nombre.label("producto_nombre"),
                        Producto.precio.label("producto_precio"),
                    )
                    .outerjoin(Producto, Producto.id == OrdenItem.producto_id)
                    .where(OrdenItem.orden_id == orden_id)
                )
            ).all()
        )

    async def get_orden_item(self, item_id: int) -> OrdenItem | None:
        return await self._session.get(OrdenItem, item_id)

    async def update_item_descuento(
        self, item_id: int, tipo: str | None, valor: Decimal | None, monto: Decimal
    ) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id == item_id)
            .values(descuento_tipo=tipo, descuento_valor=valor, descuento_monto=monto)
            .execution_options(synchronize_session=False)
        )

    async def _insertar_item(self, orden_id: int, it: dict[str, Any]) -> OrdenItem:
        item = OrdenItem(
            orden_id=orden_id,
            producto_id=it.get("producto_id"),
            promo_id=it.get("promo_id"),
            nombre_libre=it.get("nombre_libre"),
            precio_libre=it.get("precio_libre"),
            cantidad=it["cantidad"],
            precio_unitario=it.get("precio_unitario"),
            notas=it.get("notas"),
            estado=it.get("estado", "pendiente"),
        )
        self._session.add(item)
        modificadores = it.get("modificadores") or []
        if modificadores:
            await self._session.flush()
            for mod in modificadores:
                self._session.add(
                    OrdenItemModificador(
                        orden_item_id=item.id,
                        modificador_id=mod.get("modificador_id"),
                        nombre=mod["nombre"],
                        precio_extra=Decimal(str(mod.get("precio_extra", 0))),
                    )
                )
        return item

    async def crear_orden(
        self,
        mesero_id: int,
        mesa: str,
        comentarios: str,
        total: Decimal,
        items_data: list[dict[str, Any]],
    ) -> Orden:
        orden = Orden(
            mesero_id=mesero_id,
            mesa=mesa,
            comentarios=comentarios,
            estado="pendiente",
            total=total,
            fecha=now_mx(),
        )
        self._session.add(orden)
        await self._session.flush()

        for it in items_data:
            await self._insertar_item(orden.id, it)
        return orden

    async def agregar_items(
        self, orden: Orden, items_data: list[dict[str, Any]], total_adicional: Decimal
    ) -> None:
        for it in items_data:
            await self._insertar_item(orden.id, it)
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden.id)
            .values(total=Decimal(str(orden.total)) + total_adicional, estado="pendiente")
            .execution_options(synchronize_session=False)
        )

    async def set_estado_orden(self, orden_id: int, estado: str, extra: dict[str, Any] | None = None) -> None:
        vals: dict[str, Any] = {"estado": estado}
        if extra:
            vals.update(extra)
        await self._session.execute(
            update(Orden).where(Orden.id == orden_id).values(**vals)
            .execution_options(synchronize_session=False)
        )

    async def cancelar_items_orden(self, orden_id: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.orden_id == orden_id)
            .values(estado="cancelada")
            .execution_options(synchronize_session=False)
        )

    async def get_item_listo(self, orden_id: int, producto_id: int) -> OrdenItem | None:
        return await self._session.scalar(
            select(OrdenItem).where(
                OrdenItem.orden_id == orden_id,
                OrdenItem.producto_id == producto_id,
                OrdenItem.estado == "listo",
            ).limit(1)
        )

    async def set_estado_item(self, item_id: int, estado: str, motivo: str | None = None) -> None:
        vals: dict[str, Any] = {"estado": estado}
        if motivo is not None:
            vals["motivo_rechazo"] = motivo
        if estado == "entregado":
            vals["fecha_entregado"] = now_mx()
        await self._session.execute(
            update(OrdenItem).where(OrdenItem.id == item_id).values(**vals)
            .execution_options(synchronize_session=False)
        )

    async def marcar_listos_como_entregados(self, orden_id: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.orden_id == orden_id, OrdenItem.estado == "listo")
            .values(estado="entregado", fecha_entregado=now_mx())
            .execution_options(synchronize_session=False)
        )

    async def contar_items_pendientes(self, orden_id: int) -> int:
        return int(
            await self._session.scalar(
                select(func.count())
                .select_from(OrdenItem)
                .where(
                    OrdenItem.orden_id == orden_id,
                    OrdenItem.estado.notin_(["entregado", "cancelada", "cancelado"]),
                )
            )
            or 0
        )

    async def contar_items_activos(self, orden_id: int) -> int:
        return int(
            await self._session.scalar(
                select(func.count())
                .select_from(OrdenItem)
                .where(
                    OrdenItem.orden_id == orden_id,
                    OrdenItem.estado.notin_(["cancelada", "cancelado"]),
                )
            )
            or 0
        )

    async def cancelar_item_activo(
        self,
        orden_id: int,
        producto_id: int,
        cantidad: int,
        motivo: str,
        comentarios: str | None,
        user_id: int,
    ) -> Decimal:
        item = await self._session.scalar(
            select(OrdenItem).where(
                OrdenItem.orden_id == orden_id,
                OrdenItem.producto_id == producto_id,
                OrdenItem.estado != "cancelada",
            ).limit(1)
        )
        if item is None:
            from app.domain.exceptions import NotFoundError
            raise NotFoundError("Producto no encontrado en la orden", body={"error": True, "message": "El producto no está en la orden"})

        producto_nombre = ""
        precio_unitario = Decimal("0.00")
        if item.producto_id:
            prod = await self._session.get(Producto, item.producto_id)
            if prod:
                producto_nombre = prod.nombre
                precio_unitario = Decimal(str(item.precio_unitario or prod.precio or 0))

        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id == item.id)
            .values(estado="cancelada", motivo_rechazo=motivo)
            .execution_options(synchronize_session=False)
        )

        orden = await self._session.get(Orden, orden_id)
        if orden is None:
            from app.domain.exceptions import NotFoundError
            raise NotFoundError("Orden no encontrada")

        monto_restar = precio_unitario * cantidad
        nuevo_total = max(Decimal("0.00"), Decimal(str(orden.total)) - monto_restar)
        nota = f"[Item Cancelado: {producto_nombre}] Cant: {cantidad} | Motivo: {motivo} | {comentarios or ''}"
        nuevo_comentario = ((orden.comentarios or "") + "\n" + nota).strip()

        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(total=nuevo_total, comentarios=nuevo_comentario)
            .execution_options(synchronize_session=False)
        )
        return nuevo_total

    async def mesa_tiene_reserva_hoy(self, mesa_numero: str) -> bool:
        try:
            num = int(mesa_numero.split(",")[0].strip())
        except (ValueError, IndexError):
            return False
        mesa = await self._session.scalar(select(Mesa).where(Mesa.numero == num).limit(1))
        if mesa is None:
            return False
        return bool(
            await self._session.scalar(
                select(Reservacion.id)
                .where(
                    Reservacion.mesa_id == mesa.id,
                    Reservacion.estado == "pendiente",
                    func.date(Reservacion.fecha) == today_mx().strftime("%Y-%m-%d"),
                )
                .limit(1)
            )
        )

    async def liberar_mesa(self, mesa_numero: str, dinamica: bool) -> None:
        mesa_fisica = str(mesa_numero).split(",")[0].strip()
        # If sub-table suffix (e.g. "5A"), extract numeric part
        import re
        m = re.match(r"^(\d+)[A-Za-z]+$", mesa_fisica)
        if m:
            mesa_fisica = m.group(1)
            activas = int(
                await self._session.scalar(
                    select(func.count())
                    .select_from(Orden)
                    .where(
                        Orden.mesa.like(f"{mesa_fisica}%"),
                        Orden.estado.in_(ESTADOS_ACTIVOS),
                    )
                )
                or 0
            )
            if activas > 0:
                return

        try:
            num = int(mesa_fisica)
        except ValueError:
            return

        tiene_reserva = await self.mesa_tiene_reserva_hoy(mesa_fisica)
        nuevo_estado = "reservada" if tiene_reserva else "libre"
        vals: dict[str, Any] = {"estado": nuevo_estado}
        if dinamica:
            vals["mesero_id"] = None
            vals["mesa_padre_id"] = None

        await self._session.execute(
            update(Mesa)
            .where(Mesa.numero == num, Mesa.mesa_padre_id.is_(None))
            .values(**vals)
            .execution_options(synchronize_session=False)
        )
        if dinamica:
            padre_sq = select(Mesa.id).where(Mesa.numero == num, Mesa.mesa_padre_id.is_(None)).subquery()
            await self._session.execute(
                update(Mesa)
                .where(Mesa.mesa_padre_id.in_(select(padre_sq.c.id)))
                .values(estado="libre", mesero_id=None, mesa_padre_id=None)
                .execution_options(synchronize_session=False)
            )

    async def get_tipo_asignacion(self) -> str:
        negocio = await self._session.scalar(select(Negocio).limit(1))
        return negocio.tipo_asignacion_mesas if negocio and negocio.tipo_asignacion_mesas else "estatica"

    async def orden_por_pagar_hoy(self, mesa: str) -> bool:
        return bool(
            await self._session.scalar(
                select(Orden.id)
                .where(
                    Orden.mesa == mesa,
                    Orden.estado == "por_pagar",
                    func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
                )
                .limit(1)
            )
        )

    async def insertar_historial(self, orden: Orden, metodos_resumen: dict[str, float], metodo_principal: str) -> None:
        existe = await self._session.scalar(
            select(HistorialOrden.id).where(HistorialOrden.orden_id == orden.id)
        )
        if existe:
            return
        mesero = await self._session.get(Usuario, orden.mesero_id)
        mesero_nombre = (
            f"{mesero.nombre} {mesero.apellido or ''}".strip()
            if mesero and mesero.nombre
            else (mesero.usuario if mesero else "N/A")
        )
        num_items = int(
            await self._session.scalar(
                select(func.sum(OrdenItem.cantidad)).where(OrdenItem.orden_id == orden.id)
            )
            or 0
        )
        self._session.add(
            HistorialOrden(
                orden_id=orden.id,
                mesa=orden.mesa,
                fecha=orden.fecha,
                mesero_id=orden.mesero_id,
                mesero_nombre=mesero_nombre,
                num_items=num_items,
                total=orden.total,
                subtotal=orden.subtotal or orden.total,
                descuento=orden.descuento_monto or Decimal("0.00"),
                propina=orden.propina_monto,
                metodos_pago=metodos_resumen,
                metodo_pago=metodo_principal.lower(),
                tiempo_preparacion=None,
                fecha_completado=now_mx(),
            )
        )

    async def upsert_facturacion(self, orden_id: int, metodo_pago: str) -> None:
        existente = await self._session.scalar(
            select(Facturacion).where(Facturacion.orden_id == orden_id).limit(1)
        )
        ahora = now_mx()
        if existente:
            await self._session.execute(
                update(Facturacion)
                .where(Facturacion.orden_id == orden_id)
                .values(metodo_pago=metodo_pago, fecha_actualizacion=ahora)
                .execution_options(synchronize_session=False)
            )
        else:
            self._session.add(
                Facturacion(
                    orden_id=orden_id,
                    metodo_pago=metodo_pago,
                    estado="activo",
                    qr_enabled=0,
                    fecha_creacion=ahora,
                    fecha_actualizacion=ahora,
                )
            )

    async def mesas_distintas(self) -> list[str]:
        rows = (await self._session.execute(select(Orden.mesa).distinct().order_by(Orden.mesa))).scalars().all()
        return list(rows)

    async def fechas_distintas(self) -> list[str]:
        rows = (
            await self._session.execute(
                select(func.date(Orden.fecha).label("fecha_unica"))
                .distinct()
                .order_by(func.date(Orden.fecha).desc())
            )
        ).scalars().all()
        return [str(d) for d in rows]

    async def meseros_lista(self) -> list[Row[Any]]:
        return list(
            (
                await self._session.execute(
                    select(Usuario.id, Usuario.usuario.label("nombre")).where(Usuario.categoria_id == 2)
                )
            ).all()
        )

    async def update_limpiar_historial(self, user_id: int) -> None:
        await self._session.execute(
            update(Usuario)
            .where(Usuario.id == user_id)
            .values(limpiar_historial_at=now_mx())
            .execution_options(synchronize_session=False)
        )

    # --- Modificadores ---

    async def grupos_modificadores_por_producto(
        self, producto_ids: list[int]
    ) -> dict[int, list[GrupoModificador]]:
        """Grupos activos (con sus modificadores) agrupados por producto."""
        if not producto_ids:
            return {}
        from sqlalchemy.orm import selectinload

        grupos = (
            (
                await self._session.execute(
                    select(GrupoModificador)
                    .options(selectinload(GrupoModificador.modificadores))
                    .where(
                        GrupoModificador.producto_id.in_(producto_ids),
                        GrupoModificador.activo == 1,
                    )
                    .order_by(GrupoModificador.id)
                )
            )
            .scalars()
            .all()
        )
        resultado: dict[int, list[GrupoModificador]] = {}
        for g in grupos:
            resultado.setdefault(g.producto_id, []).append(g)
        return resultado

    async def grupos_modificadores_por_promocion(
        self, promo_ids: list[int]
    ) -> dict[int, list[GrupoModificador]]:
        """Grupos activos (con sus modificadores) agrupados por promoción."""
        if not promo_ids:
            return {}
        from sqlalchemy.orm import selectinload

        grupos = (
            (
                await self._session.execute(
                    select(GrupoModificador)
                    .options(selectinload(GrupoModificador.modificadores))
                    .where(
                        GrupoModificador.promocion_id.in_(promo_ids),
                        GrupoModificador.activo == 1,
                    )
                    .order_by(GrupoModificador.id)
                )
            )
            .scalars()
            .all()
        )
        resultado: dict[int, list[GrupoModificador]] = {}
        for g in grupos:
            resultado.setdefault(g.promocion_id, []).append(g)
        return resultado

    async def modificadores_de_items(self, item_ids: list[int]) -> dict[int, list[dict[str, Any]]]:
        return await modificadores_de_items(self._session, item_ids)

    # --- Mover items entre mesas ---

    async def get_item(self, item_id: int) -> OrdenItem | None:
        return await self._session.scalar(
            select(OrdenItem).where(OrdenItem.id == item_id).with_for_update()
        )

    async def reasignar_item(self, item_id: int, orden_destino_id: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id == item_id)
            .values(orden_id=orden_destino_id)
            .execution_options(synchronize_session=False)
        )

    async def set_cantidad_item(self, item_id: int, cantidad: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.id == item_id)
            .values(cantidad=cantidad)
            .execution_options(synchronize_session=False)
        )

    async def orden_activa_en_mesa(self, mesa_numero: str) -> Orden | None:
        return await self._session.scalar(
            select(Orden)
            .where(
                Orden.mesa == mesa_numero,
                Orden.estado.in_(ESTADOS_ACTIVOS),
                func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
            )
            .order_by(Orden.fecha.desc())
            .limit(1)
        )

    async def get_mesa_por_id(self, mesa_id: int) -> Mesa | None:
        return await self._session.get(Mesa, mesa_id)

    async def ocupar_mesa(self, mesa_id: int, mesero_id: int | None) -> None:
        vals: dict[str, Any] = {"estado": "ocupada"}
        if mesero_id is not None:
            vals["mesero_id"] = mesero_id
        await self._session.execute(
            update(Mesa)
            .where(Mesa.id == mesa_id)
            .values(**vals)
            .execution_options(synchronize_session=False)
        )

    def insertar_movimiento_item(
        self,
        *,
        orden_origen_id: int,
        orden_destino_id: int,
        mesa_origen: str,
        mesa_destino: str,
        producto_id: int | None,
        descripcion: str | None,
        cantidad: int,
        usuario_id: int,
    ) -> None:
        self._session.add(
            MovimientoItemMesa(
                orden_origen_id=orden_origen_id,
                orden_destino_id=orden_destino_id,
                mesa_origen=mesa_origen,
                mesa_destino=mesa_destino,
                producto_id=producto_id,
                descripcion=descripcion,
                cantidad=cantidad,
                usuario_id=usuario_id,
                fecha=now_mx(),
            )
        )

    # --- Descuentos ---

    def insertar_descuento(
        self,
        *,
        orden_id: int,
        tipo: str,
        valor: Decimal,
        monto: Decimal,
        subtotal_previo: Decimal,
        total_final: Decimal,
        usuario_id: int,
        motivo: str | None,
        estado: str = "activo",
    ) -> None:
        self._session.add(
            DescuentoAplicado(
                orden_id=orden_id,
                tipo=tipo,
                valor=valor,
                monto=monto,
                subtotal_previo=subtotal_previo,
                total_final=total_final,
                usuario_id=usuario_id,
                motivo=motivo,
                estado=estado,
                fecha=now_mx(),
            )
        )

    async def descuentos_de_orden(self, orden_id: int) -> list[Row[Any]]:
        return list(
            (
                await self._session.execute(
                    select(
                        DescuentoAplicado.id,
                        DescuentoAplicado.tipo,
                        DescuentoAplicado.valor,
                        DescuentoAplicado.monto,
                        DescuentoAplicado.subtotal_previo,
                        DescuentoAplicado.total_final,
                        DescuentoAplicado.usuario_id,
                        DescuentoAplicado.motivo,
                        DescuentoAplicado.estado,
                        DescuentoAplicado.fecha,
                        Usuario.usuario.label("usuario_nombre"),
                    )
                    .outerjoin(Usuario, DescuentoAplicado.usuario_id == Usuario.id)
                    .where(DescuentoAplicado.orden_id == orden_id)
                    .order_by(DescuentoAplicado.fecha.desc())
                )
            ).all()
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
