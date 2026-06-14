from datetime import date
from typing import Any

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.timeutils import today_mx
from app.models import CorteCaja, Orden, OrdenItem, Usuario
from app.models.usuarios import SesionEmpleado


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

        # 4. Tiempo trabajado por empleado (sesiones cerradas + sesion abierta activa)
        sesiones_stmt = select(
            SesionEmpleado.usuario_id,
            Usuario.nombre,
            Usuario.categoria_id,
            func.sum(
                func.timestampdiff(
                    text("MINUTE"),
                    SesionEmpleado.inicio,
                    func.coalesce(SesionEmpleado.fin, SesionEmpleado.ultimo_latido),
                )
            ).label("minutos_trabajados"),
            func.count(SesionEmpleado.id).label("num_sesiones"),
        ).join(Usuario, SesionEmpleado.usuario_id == Usuario.id).where(
            func.date(SesionEmpleado.inicio) >= inicio,
            func.date(SesionEmpleado.inicio) <= fin,
        ).group_by(SesionEmpleado.usuario_id, Usuario.nombre, Usuario.categoria_id)
        sesiones_result = await self._session.execute(sesiones_stmt)
        tiempo_trabajado = [
            {
                "id": r.usuario_id,
                "nombre": r.nombre,
                "categoria_id": int(r.categoria_id or 0),
                "minutos_trabajados": int(r.minutos_trabajados or 0),
                "horas_trabajadas": round(float(r.minutos_trabajados or 0) / 60, 2),
                "num_sesiones": int(r.num_sesiones or 0),
            }
            for r in sesiones_result.all()
        ]

        # 5. Promedio entrega por mesero (fecha_entregado - fecha_preparado en OrdenItem)
        entrega_stmt = (
            select(
                Orden.mesero_id,
                Usuario.nombre,
                func.avg(
                    func.timestampdiff(
                        text("MINUTE"),
                        OrdenItem.fecha_preparado,
                        OrdenItem.fecha_entregado,
                    )
                ).label("promedio_entrega_minutos"),
                func.count(OrdenItem.id).label("items_entregados"),
            )
            .join(Orden, OrdenItem.orden_id == Orden.id)
            .join(Usuario, Orden.mesero_id == Usuario.id)
            .where(
                func.date(Orden.fecha) >= inicio,
                func.date(Orden.fecha) <= fin,
                OrdenItem.fecha_preparado.isnot(None),
                OrdenItem.fecha_entregado.isnot(None),
            )
            .group_by(Orden.mesero_id, Usuario.nombre)
            .order_by(func.avg(func.timestampdiff(text("MINUTE"), OrdenItem.fecha_preparado, OrdenItem.fecha_entregado)).asc())
        )
        entrega_result = await self._session.execute(entrega_stmt)
        entrega_meseros = [
            {
                "id": r.mesero_id,
                "nombre": r.nombre,
                "promedio_entrega_minutos": round(float(r.promedio_entrega_minutos or 0), 2),
                "items_entregados": int(r.items_entregados or 0),
            }
            for r in entrega_result.all()
        ]

        # 6. Promedio preparacion cocina (fecha_preparado - orden.fecha en OrdenItem)
        prep_stmt = select(
            func.avg(
                func.timestampdiff(
                    text("MINUTE"),
                    Orden.fecha,
                    OrdenItem.fecha_preparado,
                )
            ).label("promedio_preparacion_minutos"),
            func.count(OrdenItem.id).label("items_preparados"),
        ).join(Orden, OrdenItem.orden_id == Orden.id).where(
            func.date(Orden.fecha) >= inicio,
            func.date(Orden.fecha) <= fin,
            OrdenItem.fecha_preparado.isnot(None),
        )
        prep_result = (await self._session.execute(prep_stmt)).one()
        promedio_preparacion = round(float(prep_result.promedio_preparacion_minutos or 0), 2)
        items_preparados = int(prep_result.items_preparados or 0)

        return {
            "error": False,
            "data": {
                "periodo": {"inicio": str(inicio), "fin": str(fin)},
                "ventas_meseros": ventas_meseros,
                "tiempo_cocina_promedio": tiempo_promedio,
                "actividad_cajeros": actividad_cajeros,
                "tiempo_trabajado": tiempo_trabajado,
                "entrega_meseros": entrega_meseros,
                "preparacion_cocina": {
                    "promedio_preparacion_minutos": promedio_preparacion,
                    "items_preparados": items_preparados,
                },
            },
        }
