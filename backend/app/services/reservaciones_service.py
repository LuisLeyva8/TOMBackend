from datetime import date
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import today_mx
from app.repositories.reservaciones_repository import ReservacionesRepository


class ReservacionesService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ReservacionesRepository(session)

    async def index(self, fecha: str | None) -> dict[str, Any]:
        parsed: date | None = date.fromisoformat(fecha) if fecha else None
        reservaciones = await self._repo.listar(parsed)
        return {"error": False, "reservaciones": reservaciones}

    async def crear(
        self,
        mesa_id: int,
        nombre_cliente: str,
        fecha_str: str,
        hora_str: str,
        personas: int,
    ) -> dict[str, Any]:
        fecha = date.fromisoformat(fecha_str)
        reservacion_id = await self._repo.crear(mesa_id, nombre_cliente, fecha, hora_str, personas)

        if fecha == today_mx():
            await self._repo.marcar_mesa_reservada(mesa_id)

        await self._repo.commit()
        return {"error": False, "message": "Reservación creada.", "id": reservacion_id}

    async def actualizar_estado(self, reservacion_id: int, estado: str) -> dict[str, Any]:
        r = await self._repo.get(reservacion_id)
        if not r:
            return {"error": True, "message": "Reservación no encontrada."}

        await self._repo.actualizar(reservacion_id, {"estado": estado})

        if estado in ("cancelada", "no_show"):
            await self._repo.liberar_mesa_si_sin_pendientes(r.mesa_id)

        await self._repo.commit()
        return {"error": False, "message": "Estado de reservación actualizado."}

    async def actualizar(
        self,
        reservacion_id: int,
        mesa_id: int,
        nombre_cliente: str,
        fecha_str: str,
        hora_str: str,
        personas: int,
    ) -> dict[str, Any]:
        from datetime import time as time_type
        hora_time = time_type.fromisoformat(hora_str)
        await self._repo.actualizar(
            reservacion_id,
            {
                "mesa_id": mesa_id,
                "cliente": nombre_cliente,
                "fecha": date.fromisoformat(fecha_str),
                "hora": hora_time,
                "personas": personas,
            },
        )
        await self._repo.commit()
        return {"error": False, "message": "Reservación actualizada."}

    async def eliminar(self, reservacion_id: int) -> dict[str, Any]:
        r = await self._repo.get(reservacion_id)
        mesa_id = r.mesa_id if r else None

        await self._repo.eliminar(reservacion_id)

        if mesa_id is not None:
            await self._repo.liberar_mesa_si_sin_pendientes(mesa_id)

        await self._repo.commit()
        return {"error": False, "message": "Reservación eliminada."}
