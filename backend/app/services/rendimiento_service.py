from datetime import date
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import today_mx
from app.models import CorteCaja, Orden, Usuario


class RendimientoService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_estadisticas(
        self,
        fecha_inicio: str | None,
        fecha_fin: str | None,
    ) -> dict[str, Any]:
        hoy = today_mx()
        inicio: date = (
            date.fromisoformat(fecha_inicio)
            if fecha_inicio
            else date(hoy.year, hoy.month, 1)
        )
        fin: date = date.fromisoformat(fecha_fin) if fecha_fin else hoy

        # 1. Ventas por mesero
        ventas_stmt = (
            select(
                Usuario.id,
                Usuario.nombre,
                func.count(Orden.id).label("total_ordenes"),
                func.sum(Orden.total).label("total_ventas"),
            )
            .join(Usuario, Orden.mesero_id == Usuario.id)
            .where(
                Orden.fecha >= inicio,
                Orden.fecha <= fin,
                Orden.estado != "cancelada",
            )
            .group_by(Usuario.id, Usuario.nombre)
            .order_by(func.sum(Orden.total).desc())
        )
        ventas_result = await self._session.execute(ventas_stmt)
        ventas_meseros = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "total_ordenes": int(r.total_ordenes or 0),
                "total_ventas": str(r.total_ventas or "0.00"),
            }
            for r in ventas_result.all()
        ]

        # 2. Tiempo promedio de cocina (minutos)
        tiempo_stmt = select(
            func.avg(
                func.timestampdiff(
                    text("MINUTE"),
                    Orden.fecha,
                    Orden.fecha_completado,
                )
            ).label("tiempo_promedio_minutos")
        ).where(
            Orden.fecha >= inicio,
            Orden.fecha <= fin,
            Orden.estado == "completada",
            Orden.fecha_completado.isnot(None),
        )
        tiempo_result = await self._session.scalar(tiempo_stmt)
        tiempo_promedio = round(float(tiempo_result or 0), 2)

        # 3. Actividad cajeros (cortes de caja)
        cajeros_stmt = (
            select(
                Usuario.id,
                Usuario.nombre,
                func.count(CorteCaja.id).label("cortes_realizados"),
                func.sum(CorteCaja.monto_total).label("dinero_procesado"),
            )
            .join(Usuario, CorteCaja.usuario_id == Usuario.id)
            .where(
                func.date(CorteCaja.fecha) >= inicio,
                func.date(CorteCaja.fecha) <= fin,
            )
            .group_by(Usuario.id, Usuario.nombre)
        )
        cajeros_result = await self._session.execute(cajeros_stmt)
        actividad_cajeros = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "cortes_realizados": int(r.cortes_realizados or 0),
                "dinero_procesado": str(r.dinero_procesado or "0.00"),
            }
            for r in cajeros_result.all()
        ]

        return {
            "error": False,
            "data": {
                "periodo": {"inicio": str(inicio), "fin": str(fin)},
                "ventas_meseros": ventas_meseros,
                "tiempo_cocina_promedio": tiempo_promedio,
                "actividad_cajeros": actividad_cajeros,
            },
        }
