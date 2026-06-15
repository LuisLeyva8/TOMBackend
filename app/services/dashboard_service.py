import asyncio
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import fmt_datetime
from app.core.timeutils import now_mx, today_mx
from app.repositories.dashboard_repository import DashboardRepository


def _rango(filtro: str) -> tuple[datetime, datetime]:
    hoy = today_mx()
    if filtro == "yesterday":
        inicio = datetime.combine(hoy - timedelta(days=1), datetime.min.time())
        fin = datetime.combine(hoy - timedelta(days=1), datetime.max.time().replace(microsecond=0))
    elif filtro == "week":
        lunes = hoy - timedelta(days=hoy.weekday())
        inicio = datetime.combine(lunes, datetime.min.time())
        fin = datetime.combine(lunes + timedelta(days=6), datetime.max.time().replace(microsecond=0))
    elif filtro == "month":
        inicio = datetime.combine(hoy.replace(day=1), datetime.min.time())
        if hoy.month == 12:
            primer_prox = hoy.replace(year=hoy.year + 1, month=1, day=1)
        else:
            primer_prox = hoy.replace(month=hoy.month + 1, day=1)
        fin = datetime.combine(primer_prox - timedelta(days=1), datetime.max.time().replace(microsecond=0))
    else:
        inicio = datetime.combine(hoy, datetime.min.time())
        fin = datetime.combine(hoy, datetime.max.time().replace(microsecond=0))
    return inicio, fin


_DUMMY_CATEGORIAS = [
    {"categoria": "Tacos", "cantidad_productos": 50, "total_ventas": 5000},
    {"categoria": "Bebidas", "cantidad_productos": 35, "total_ventas": 3000},
    {"categoria": "Postres", "cantidad_productos": 20, "total_ventas": 2000},
    {"categoria": "Quesadillas", "cantidad_productos": 15, "total_ventas": 1500},
    {"categoria": "Entradas", "cantidad_productos": 10, "total_ventas": 1000},
]

_DUMMY_PRODUCTOS = [
    {"producto": "Taco al Pastor", "veces_ordenado": 120, "cantidad_total": 180},
    {"producto": "Quesadilla de Bistec", "veces_ordenado": 85, "cantidad_total": 95},
    {"producto": "Agua de Horchata", "veces_ordenado": 75, "cantidad_total": 85},
    {"producto": "Taco de Suadero", "veces_ordenado": 65, "cantidad_total": 80},
    {"producto": "Burrito Especial", "veces_ordenado": 50, "cantidad_total": 62},
]


class DashboardService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = DashboardRepository(session)

    async def stats(self, filtro: str) -> dict[str, Any]:
        inicio, fin = _rango(filtro)
        fin_excl = fin + timedelta(seconds=1)
        hace_3_dias = now_mx().replace(tzinfo=None) - timedelta(days=3)
        hace_una_hora = now_mx().replace(tzinfo=None) - timedelta(hours=1)

        # Grupo 1: queries totalmente independientes entre sí
        (
            ordenes_pend,
            ordenes_rec,
            mesas,
            meseros_list,
            ventas_preservadas_row,
            categorias_rows,
            ordenes_completadas,
            ventas_ultima_hora_row,
            totales_pago,
            productos_rows,
        ) = await asyncio.gather(
            self._repo.ordenes_pendientes(desde=hace_3_dias),
            self._repo.ordenes_recientes(),
            self._repo.mesas(),
            self._repo.meseros(),
            self._repo.ventas_preservadas(inicio, fin_excl),
            self._repo.ventas_por_categoria(inicio, fin_excl),
            self._repo.ordenes_completadas(inicio, fin_excl),
            self._repo.ventas_ultima_hora(inicio, fin_excl, hace_una_hora),
            self._repo.totales_por_metodo_pago(inicio, fin_excl),
            self._repo.productos_populares(inicio, fin_excl),
        )

        # Grupo 2: requiere meseros_list (ids) para filtrar sesiones activas
        conteos_hoy, trabajando_ids = await asyncio.gather(
            self._repo.conteo_ordenes_por_mesero(inicio, fin_excl),
            self._repo.sesiones_activas_ids(),
        )

        ordenes_pend_list = [
            {
                "id": r.id,
                "mesa": r.mesa,
                "fecha": fmt_datetime(r.fecha),
                "estado": r.estado,
                "mesero_nombre": r.mesero_nombre,
            }
            for r in ordenes_pend
        ]

        ordenes_rec_list = [
            {
                "id": r.id,
                "mesa": r.mesa,
                "fecha": fmt_datetime(r.fecha),
                "estado": r.estado,
                "total": float(r.total),
                "mesero_nombre": r.mesero_nombre,
            }
            for r in ordenes_rec
        ]

        total_mesas = len(mesas)
        mesas_ocupadas = sum(1 for m in mesas if m.estado == "ocupada")
        porcentaje = round((mesas_ocupadas / total_mesas) * 100) if total_mesas else 0

        meseros_out = [
            {
                "id": m.id,
                "usuario": m.usuario,
                "total_ordenes": conteos_hoy.get(m.id, 0),
                "trabajando": m.id in trabajando_ids,
            }
            for m in meseros_list
        ]

        ventas_preservadas, num_eliminaciones = ventas_preservadas_row

        categorias_data = [
            {
                "categoria": r.categoria,
                "cantidad_productos": int(r.cantidad_productos),
                "total_ventas": float(r.total_ventas),
            }
            for r in categorias_rows
        ] or _DUMMY_CATEGORIAS

        total_ventas_actuales = sum(c["total_ventas"] for c in categorias_data)
        total_ventas_del_dia = total_ventas_actuales + float(ventas_preservadas)

        ventas_ultima_hora = float(ventas_ultima_hora_row)
        total_efectivo = float(totales_pago.get("efectivo", Decimal("0")))
        total_tarjeta = float(totales_pago.get("tarjeta", Decimal("0")))

        productos_data = [
            {
                "producto": r.producto,
                "veces_ordenado": int(r.veces_ordenado),
                "cantidad_total": int(r.cantidad_total),
            }
            for r in productos_rows
        ] or _DUMMY_PRODUCTOS

        ahora = now_mx()
        return {
            "error": False,
            "ordenes_pendientes": ordenes_pend_list,
            "ordenes_recientes": ordenes_rec_list,
            "mesas": {
                "total_mesas": total_mesas,
                "mesas_ocupadas": mesas_ocupadas,
                "porcentaje_ocupacion": porcentaje,
                "mesas": [
                    {"id": m.id, "numero": m.numero, "estado": m.estado, "capacidad": m.capacidad}
                    for m in mesas
                ],
            },
            "meseros": meseros_out,
            "ventas": {
                "total_ventas": total_ventas_del_dia,
                "total_ordenes": ordenes_completadas,
                "ventas_ultima_hora": ventas_ultima_hora,
                "ventas_preservadas": float(ventas_preservadas),
                "num_eliminaciones": num_eliminaciones,
                "total_efectivo": total_efectivo,
                "total_tarjeta": total_tarjeta,
            },
            "ventas_por_categoria": categorias_data,
            "productos_populares": productos_data,
            "timestamp": ahora.strftime("%Y-%m-%d %H:%M:%S"),
            "filtro_aplicado": filtro,
            "fecha_inicio": inicio.strftime("%Y-%m-%d %H:%M:%S"),
            "fecha_fin": fin.strftime("%Y-%m-%d %H:%M:%S"),
        }
