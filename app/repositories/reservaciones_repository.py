from datetime import date, datetime, time
from typing import Any

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Mesa, Reservacion


class ReservacionesRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def listar(self, fecha: date | None = None) -> list[dict[str, Any]]:
        stmt = (
            select(
                Reservacion.id,
                Reservacion.mesa_id,
                Mesa.numero.label("numero_mesa"),
                Reservacion.cliente.label("nombre_cliente"),
                Reservacion.fecha,
                Reservacion.hora,
                Reservacion.personas,
                Reservacion.estado,
                Reservacion.fecha_creacion,
            )
            .join(Mesa, Reservacion.mesa_id == Mesa.id)
            .order_by(Reservacion.hora)
        )
        if fecha is not None:
            stmt = stmt.where(Reservacion.fecha == fecha)
        result = await self._session.execute(stmt)
        return [
            {
                "id": r.id,
                "mesa_id": r.mesa_id,
                "numero_mesa": r.numero_mesa,
                "nombre_cliente": r.nombre_cliente,
                "fecha": str(r.fecha),
                "hora": str(r.hora),
                "personas": r.personas,
                "estado": r.estado,
                "fecha_creacion": r.fecha_creacion.isoformat() if r.fecha_creacion else None,
            }
            for r in result.all()
        ]

    async def get(self, reservacion_id: int) -> Reservacion | None:
        return await self._session.get(Reservacion, reservacion_id)

    async def crear(
        self,
        mesa_id: int,
        cliente: str,
        fecha: date,
        hora_str: str,
        personas: int,
    ) -> int:
        hora_time = time.fromisoformat(hora_str)
        fecha_hora = datetime.combine(fecha, hora_time)
        r = Reservacion(
            mesa_id=mesa_id,
            cliente=cliente,
            fecha=fecha,
            hora=hora_time,
            fecha_hora=fecha_hora,
            personas=personas,
            estado="pendiente",
        )
        self._session.add(r)
        await self._session.flush()
        return r.id

    async def actualizar(self, reservacion_id: int, valores: dict[str, Any]) -> None:
        await self._session.execute(
            update(Reservacion).where(Reservacion.id == reservacion_id).values(**valores)
        )

    async def eliminar(self, reservacion_id: int) -> None:
        await self._session.execute(delete(Reservacion).where(Reservacion.id == reservacion_id))

    async def tiene_pendientes(self, mesa_id: int, excepto_id: int | None = None) -> bool:
        stmt = select(func.count(Reservacion.id)).where(
            Reservacion.mesa_id == mesa_id,
            Reservacion.estado == "pendiente",
        )
        if excepto_id is not None:
            stmt = stmt.where(Reservacion.id != excepto_id)
        count = await self._session.scalar(stmt)
        return (count or 0) > 0

    async def marcar_mesa_reservada(self, mesa_id: int) -> None:
        await self._session.execute(
            update(Mesa).where(Mesa.id == mesa_id).values(estado="reservada")
        )

    async def liberar_mesa_si_sin_pendientes(self, mesa_id: int) -> None:
        tiene = await self.tiene_pendientes(mesa_id)
        if not tiene:
            await self._session.execute(
                update(Mesa)
                .where(Mesa.id == mesa_id, Mesa.estado == "reservada")
                .values(estado="libre")
            )

    async def commit(self) -> None:
        await self._session.commit()
