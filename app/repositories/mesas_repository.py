import json
from collections.abc import Sequence
from decimal import Decimal
from typing import Any

from sqlalchemy import Row, String, cast, collate, delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import now_mx, today_mx
from app.models import LogActividad, Mesa, MovimientoMesa, Negocio, Orden, OrdenItem, Usuario

# Estados que Laravel considera "activos" al cascadar/transferir órdenes de una mesa.
ESTADOS_ORDEN_ACTIVA = ["pendiente", "preparacion", "preparando", "listo", "entregado", "por_pagar"]
# abrirMesa usa una lista distinta (sin 'preparando') — paridad con el PHP.
ESTADOS_ORDEN_ACTIVA_ABRIR = ["pendiente", "preparacion", "listo", "entregado", "por_pagar"]


class MesasRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_mesas(self, estado: str | None) -> Sequence[Row[Any]]:
        num_ordenes = (
            select(func.count())
            .select_from(Orden)
            .where(
                Orden.mesa == collate(cast(Mesa.numero, String), "utf8mb4_unicode_ci"),
                Orden.estado.notin_(["cancelada", "completada"]),
            )
            .correlate(Mesa)
            .scalar_subquery()
        )
        stmt = (
            select(
                Mesa.id,
                Mesa.numero,
                Mesa.capacidad,
                Mesa.estado,
                Mesa.mesero_id,
                Mesa.qr_token,
                Mesa.mesa_padre_id,
                Usuario.nombre.label("mesero_nombre"),
                Usuario.apellido.label("mesero_apellido"),
                num_ordenes.label("num_ordenes"),
            )
            .outerjoin(Usuario, Mesa.mesero_id == Usuario.id)
            .order_by(Mesa.numero)
        )
        if estado:
            stmt = stmt.where(Mesa.estado == estado)
        return (await self._session.execute(stmt)).all()

    async def estados_de_todas(self) -> Sequence[str]:
        return (await self._session.execute(select(Mesa.estado))).scalars().all()

    async def numero_existe(self, numero: int) -> bool:
        existe = await self._session.scalar(select(Mesa.id).where(Mesa.numero == numero))
        return existe is not None

    async def numero_existe_para_otro(self, numero: int, exclude_id: int) -> bool:
        existe = await self._session.scalar(
            select(Mesa.id).where(Mesa.numero == numero, Mesa.id != exclude_id)
        )
        return existe is not None

    async def crear_mesa(self, numero: int, capacidad: int) -> int:
        mesa = Mesa(numero=numero, capacidad=capacidad, estado="libre")
        self._session.add(mesa)
        await self._session.flush()
        return mesa.id

    async def get_mesa(self, mesa_id: int) -> Mesa | None:
        return await self._session.get(Mesa, mesa_id)

    async def lock_mesa(self, mesa_id: int) -> Mesa | None:
        return await self._session.scalar(select(Mesa).where(Mesa.id == mesa_id).with_for_update())

    async def ids_existentes(self, mesa_ids: list[int]) -> set[int]:
        rows = (await self._session.execute(select(Mesa.id).where(Mesa.id.in_(mesa_ids)))).scalars()
        return set(rows)

    async def lock_mesas(self, mesa_ids: list[int]) -> Sequence[Mesa]:
        return (
            (await self._session.execute(select(Mesa).where(Mesa.id.in_(mesa_ids)).with_for_update()))
            .scalars()
            .all()
        )

    async def actualizar_mesa(self, mesa_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.id == mesa_id)
            .values(**valores)
            .execution_options(synchronize_session=False)
        )

    async def liberar_hijas(self, mesa_padre_id: int) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.mesa_padre_id == mesa_padre_id)
            .values(estado="libre", mesero_id=None, mesa_padre_id=None)
            .execution_options(synchronize_session=False)
        )

    async def cancelar_ordenes_activas(self, mesa_numero: str) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.mesa == mesa_numero, Orden.estado.in_(ESTADOS_ORDEN_ACTIVA))
            .values(estado="cancelada")
            .execution_options(synchronize_session=False)
        )

    async def eliminar_mesa(self, mesa_id: int) -> None:
        await self._session.execute(
            delete(Mesa).where(Mesa.id == mesa_id).execution_options(synchronize_session=False)
        )

    async def usuario_existe(self, usuario_id: int) -> bool:
        existe = await self._session.scalar(select(Usuario.id).where(Usuario.id == usuario_id))
        return existe is not None

    async def transferir_ordenes_activas(self, mesa_numero: str, mesero_id: int) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.mesa == mesa_numero, Orden.estado.in_(ESTADOS_ORDEN_ACTIVA))
            .values(mesero_id=mesero_id)
            .execution_options(synchronize_session=False)
        )

    async def get_tipo_asignacion(self) -> str:
        negocio = await self._session.scalar(select(Negocio).limit(1))
        return negocio.tipo_asignacion_mesas if negocio and negocio.tipo_asignacion_mesas else "estatica"

    async def listar_disponibles(self, dinamica: bool, mesero_id: int) -> Sequence[Mesa]:
        stmt = (
            select(Mesa)
            .where(Mesa.estado == "libre", Mesa.mesa_padre_id.is_(None))
            .order_by(Mesa.numero)
        )
        if dinamica:
            stmt = stmt.where(Mesa.mesero_id.is_(None))
        else:
            stmt = stmt.where(Mesa.mesero_id == mesero_id)
        return (await self._session.execute(stmt)).scalars().all()

    async def ocupar_mesas(self, mesa_ids: list[int], mesero_id: int | None) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.id.in_(mesa_ids))
            .values(estado="ocupada", mesero_id=mesero_id)
            .execution_options(synchronize_session=False)
        )

    async def ocupar_mesas_estatica(self, mesa_ids: list[int]) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.id.in_(mesa_ids))
            .values(estado="ocupada")
            .execution_options(synchronize_session=False)
        )

    async def asignar_padre(self, mesa_ids: list[int], padre_id: int) -> None:
        await self._session.execute(
            update(Mesa)
            .where(Mesa.id.in_(mesa_ids))
            .values(mesa_padre_id=padre_id)
            .execution_options(synchronize_session=False)
        )

    async def liberar_grupo(self, mesa_id: int, limpiar_mesero: bool) -> None:
        valores: dict[str, Any] = {"estado": "libre", "mesa_padre_id": None}
        if limpiar_mesero:
            valores["mesero_id"] = None
        await self._session.execute(
            update(Mesa)
            .where(or_(Mesa.id == mesa_id, Mesa.mesa_padre_id == mesa_id))
            .values(**valores)
            .execution_options(synchronize_session=False)
        )

    async def orden_activa_hoy(self, mesa_numero: str) -> Orden | None:
        return await self._session.scalar(
            select(Orden)
            .where(
                Orden.mesa == mesa_numero,
                Orden.estado.in_(ESTADOS_ORDEN_ACTIVA_ABRIR),
                func.date(Orden.fecha) == today_mx().strftime("%Y-%m-%d"),
            )
            .limit(1)
        )

    async def orden_activa(self, mesa_numero: str) -> Orden | None:
        return await self._session.scalar(
            select(Orden)
            .where(Orden.mesa == mesa_numero, Orden.estado.in_(ESTADOS_ORDEN_ACTIVA))
            .limit(1)
        )

    async def crear_orden_inicial(
        self, mesero_id: int, mesa_numero: str, mesa_id: int, personas: int
    ) -> int:
        orden = Orden(
            mesero_id=mesero_id,
            mesa=mesa_numero,
            mesa_id=mesa_id,
            personas=personas,
            estado="pendiente",
            total=Decimal("0.00"),
            fecha=now_mx(),
        )
        self._session.add(orden)
        await self._session.flush()
        return orden.id

    async def mover_orden(self, orden_id: int, mesa_numero: str, mesa_id: int) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(mesa=mesa_numero, mesa_id=mesa_id)
            .execution_options(synchronize_session=False)
        )

    async def mesas_hijas(self, mesa_padre_id: int) -> Sequence[Mesa]:
        return (
            (await self._session.execute(select(Mesa).where(Mesa.mesa_padre_id == mesa_padre_id)))
            .scalars()
            .all()
        )

    async def reasignar_items_de_orden(self, orden_origen_id: int, orden_destino_id: int) -> None:
        await self._session.execute(
            update(OrdenItem)
            .where(OrdenItem.orden_id == orden_origen_id)
            .values(orden_id=orden_destino_id)
            .execution_options(synchronize_session=False)
        )

    async def actualizar_orden(self, orden_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Orden)
            .where(Orden.id == orden_id)
            .values(**valores)
            .execution_options(synchronize_session=False)
        )

    def insertar_movimiento_mesa(
        self,
        *,
        orden_id: int | None,
        mesa_origen: str,
        mesa_destino: str,
        tipo: str,
        usuario_id: int,
        detalles: Any = None,
    ) -> None:
        self._session.add(
            MovimientoMesa(
                orden_id=orden_id,
                mesa_origen=mesa_origen,
                mesa_destino=mesa_destino,
                tipo=tipo,
                usuario_id=usuario_id,
                detalles=detalles,
                fecha=now_mx(),
            )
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
