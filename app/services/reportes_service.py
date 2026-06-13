from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import fmt_date, fmt_datetime
from app.core.timeutils import today_mx
from app.domain.exceptions import NotFoundError
from app.repositories.reportes_repository import ReportesRepository


def _parse_rango(inicio_str: str | None, fin_str: str | None) -> tuple[datetime, datetime]:
    hoy = today_mx()
    try:
        inicio_d = date.fromisoformat(inicio_str) if inicio_str else hoy
    except ValueError:
        inicio_d = hoy
    try:
        fin_d = date.fromisoformat(fin_str) if fin_str else hoy
    except ValueError:
        fin_d = hoy
    return (
        datetime.combine(inicio_d, datetime.min.time()),
        datetime.combine(fin_d, datetime.max.time().replace(microsecond=0)) + timedelta(seconds=1),
    )


class ReportesService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ReportesRepository(session)

    async def generar(self, tipo: str, inicio_str: str | None, fin_str: str | None) -> dict[str, Any]:
        inicio, fin = _parse_rango(inicio_str, fin_str)

        if tipo == "ventas":
            return await self._ventas(inicio, fin)
        if tipo == "productos":
            return await self._productos(inicio, fin)
        if tipo == "meseros":
            return await self._meseros(inicio, fin)
        if tipo == "mesas":
            return await self._mesas(inicio, fin)
        if tipo == "mermas":
            return await self._mermas(inicio, fin)
        if tipo == "cogs":
            return await self._cogs(inicio, fin)
        if tipo == "stock_critico":
            return await self._stock_critico()
        if tipo == "cancelaciones":
            return await self._cancelaciones(inicio, fin)
        if tipo == "arqueo_caja":
            return await self._arqueo_caja(inicio, fin)
        if tipo == "matriz_bc":
            return await self._matriz_bc(inicio, fin)
        if tipo == "ticket_promedio":
            return await self._ticket_promedio(inicio, fin)
        if tipo == "mapa_calor":
            return await self._mapa_calor(inicio, fin)
        if tipo == "consumo_interno":
            return await self._consumo_interno(inicio, fin)
        if tipo == "todos":
            return await self._todos(inicio, fin)
        return {"error": True, "message": f"Tipo de reporte '{tipo}' no reconocido"}

    async def _ventas(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.ordenes_venta(inicio, fin)
        por_dia: dict[str, float] = {}
        total = Decimal("0")
        for r in rows:
            dia = str(r.fecha.date()) if r.fecha else "?"
            por_dia[dia] = por_dia.get(dia, 0.0) + float(r.total)
            total += Decimal(str(r.total))
        ventas = [{"fecha": d, "total": v, "num_ordenes": 0} for d, v in sorted(por_dia.items())]
        conteos: dict[str, int] = {}
        for r in rows:
            dia = str(r.fecha.date()) if r.fecha else "?"
            conteos[dia] = conteos.get(dia, 0) + 1
        for v in ventas:
            v["num_ordenes"] = conteos.get(v["fecha"], 0)
        return {"error": False, "tipo": "ventas", "datos": ventas, "total": float(total)}

    async def _productos(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.productos_top(inicio, fin)
        datos = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "cantidad": int(r.cantidad),
                "precio": float(r.precio),
                "total": float(r.total),
            }
            for r in rows
        ]
        return {"error": False, "tipo": "productos", "datos": datos}

    async def _meseros(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.ventas_por_mesero(inicio, fin)
        datos = [
            {
                "mesero_id": r.mesero_id,
                "mesero": r.mesero,
                "num_ordenes": int(r.num_ordenes),
                "total": float(r.total),
            }
            for r in rows
        ]
        return {"error": False, "tipo": "meseros", "datos": datos}

    async def _mesas(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.ordenes_mesas(inicio, fin)
        por_mesa: dict[str, dict[str, Any]] = {}
        for r in rows:
            mesa = r.mesa
            if mesa not in por_mesa:
                por_mesa[mesa] = {"mesa": mesa, "num_ordenes": 0, "total": 0.0, "tiempo_total_min": 0}
            por_mesa[mesa]["num_ordenes"] += 1
            por_mesa[mesa]["total"] += float(r.total)
            if r.fecha and r.fecha_completado:
                minutos = int((r.fecha_completado - r.fecha).total_seconds() // 60)
                por_mesa[mesa]["tiempo_total_min"] += minutos
        datos = []
        for d in por_mesa.values():
            n = d["num_ordenes"]
            d["tiempo_promedio_min"] = round(d["tiempo_total_min"] / n) if n else 0
            datos.append(d)
        return {"error": False, "tipo": "mesas", "datos": datos}

    async def _mermas(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.mermas(inicio, fin)
        datos = [
            {
                "id": r.id,
                "item_nombre": r.item_nombre,
                "cantidad": int(r.cantidad),
                "motivo": r.motivo,
                "costo_perdido": float(r.costo_perdido) if r.costo_perdido else 0.0,
                "fecha_registro": fmt_datetime(r.fecha_registro),
            }
            for r in rows
        ]
        total_costo = sum(d["costo_perdido"] for d in datos)
        return {"error": False, "tipo": "mermas", "datos": datos, "total_costo": total_costo}

    async def _cogs(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        costos = await self._repo.costos_receta()
        rows = await self._repo.productos_top(inicio, fin)
        valor_inventario = float(await self._repo.inventario_valor_total())
        compras = float(await self._repo.movimientos_valor("entrada", inicio, fin))
        mermas = float(await self._repo.movimientos_valor("merma", inicio, fin))
        cogs_total = compras - mermas
        por_producto = []
        for r in rows:
            costo_unit = float(costos.get(r.id, Decimal("0")))
            por_producto.append(
                {
                    "nombre": r.nombre,
                    "cantidad_vendida": int(r.cantidad),
                    "precio_venta": float(r.precio),
                    "costo_unitario": costo_unit,
                    "cogs": costo_unit * int(r.cantidad),
                    "margen": float(r.precio) - costo_unit,
                }
            )
        return {
            "error": False,
            "tipo": "cogs",
            "cogs_total": cogs_total,
            "valor_inventario": valor_inventario,
            "compras": compras,
            "mermas": mermas,
            "por_producto": por_producto,
        }

    async def _stock_critico(self) -> dict[str, Any]:
        rows = await self._repo.stock_critico()
        datos = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "cantidad": float(r.cantidad),
                "stock_minimo": float(r.stock_minimo) if r.stock_minimo else 0.0,
                "unidad_medida": r.unidad_medida,
            }
            for r in rows
        ]
        return {"error": False, "tipo": "stock_critico", "datos": datos}

    async def _cancelaciones(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.cancelaciones(inicio, fin)
        cortesias = await self._repo.cortesias_por_mesero(inicio, fin)
        datos = [
            {
                "id": r.id,
                "producto": r.producto,
                "cantidad": int(r.cantidad),
                "motivo": r.motivo,
                "autorizador": r.autorizador,
                "fecha": fmt_datetime(r.fecha),
                "precio": float(r.precio),
            }
            for r in rows
        ]
        cortesias_data = [
            {"mesero": c.mesero, "cantidad": int(c.cantidad), "total": float(c.total)}
            for c in cortesias
        ]
        return {"error": False, "tipo": "cancelaciones", "datos": datos, "cortesias": cortesias_data}

    async def _arqueo_caja(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.arqueos_caja(inicio, fin)
        datos = [
            {
                "id": r.id,
                "cajero": r.cajero,
                "fecha": fmt_datetime(r.fecha),
                "monto_total": float(r.monto_total) if r.monto_total else 0.0,
                "monto_real": float(r.monto_real) if r.monto_real else 0.0,
                "tipo": r.tipo,
            }
            for r in rows
        ]
        return {"error": False, "tipo": "arqueo_caja", "datos": datos}

    async def _matriz_bc(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.ventas_producto_bc(inicio, fin)
        costos = await self._repo.costos_receta()
        if not rows:
            return {"error": False, "tipo": "matriz_bc", "datos": []}
        max_ventas = max(int(r.cantidad_vendida) for r in rows)
        media_ventas = sum(int(r.cantidad_vendida) for r in rows) / len(rows)
        ingresos = [float(r.precio) * int(r.cantidad_vendida) for r in rows]
        media_ingreso = sum(ingresos) / len(rows) if rows else 0
        datos = []
        for i, r in enumerate(rows):
            ingreso = ingresos[i]
            costo = float(costos.get(r.id, Decimal("0"))) * int(r.cantidad_vendida)
            margen = ingreso - costo
            alta_popularidad = int(r.cantidad_vendida) >= media_ventas
            alto_margen = ingreso >= media_ingreso
            if alta_popularidad and alto_margen:
                cuadrante = "Estrella"
            elif alta_popularidad:
                cuadrante = "Caballo de Trabajo"
            elif alto_margen:
                cuadrante = "Acertijo"
            else:
                cuadrante = "Perro"
            datos.append(
                {
                    "id": r.id,
                    "nombre": r.nombre,
                    "precio": float(r.precio),
                    "cantidad_vendida": int(r.cantidad_vendida),
                    "ingreso_total": ingreso,
                    "cuadrante": cuadrante,
                }
            )
        return {"error": False, "tipo": "matriz_bc", "datos": datos}

    async def _ticket_promedio(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        total, conteo = await self._repo.ticket_promedio(inicio, fin)
        promedio = float(total) / conteo if conteo else 0.0
        return {
            "error": False,
            "tipo": "ticket_promedio",
            "total_ventas": float(total),
            "num_ordenes": conteo,
            "ticket_promedio": round(promedio, 2),
        }

    async def _mapa_calor(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.ordenes_mapa_calor(inicio, fin)
        calor: dict[int, float] = {h: 0.0 for h in range(24)}
        for r in rows:
            if r.fecha:
                calor[r.fecha.hour] += float(r.total)
        datos = [{"hora": h, "total_ventas": round(calor[h], 2)} for h in range(24)]
        return {"error": False, "tipo": "mapa_calor", "datos": datos}

    async def _consumo_interno(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        rows = await self._repo.consumo_interno(inicio, fin)
        datos = [
            {
                "id": r.id,
                "fecha": fmt_datetime(r.fecha),
                "mesa": r.mesa,
                "comentarios": r.comentarios,
                "total": float(r.total),
                "usuario": r.usuario,
            }
            for r in rows
        ]
        return {"error": False, "tipo": "consumo_interno", "datos": datos}

    async def _todos(self, inicio: datetime, fin: datetime) -> dict[str, Any]:
        resultados = {}
        for tipo in ("ventas", "productos", "meseros", "mesas", "mermas", "stock_critico", "cancelaciones", "ticket_promedio", "mapa_calor"):
            resultados[tipo] = await self.generar(tipo, None, None)
        return {"error": False, "tipo": "todos", "reportes": resultados}

    async def ticket(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        items = await self._repo.items_ticket(orden_id)
        mods_map = await self._repo.modificadores_de_items([r.item_id for r in items])
        mesero = await self._repo.usuario_de_orden(orden.mesero_id)
        await self._repo.marcar_ticket_generado(orden_id)
        await self._repo.commit()
        items_data = [
            {
                "cantidad": r.cantidad,
                "producto_nombre": r.producto_nombre,
                "producto_precio": float(r.producto_precio) if r.producto_precio else 0.0,
                "notas": r.notas,
                "modificadores": mods_map.get(r.item_id, []),
            }
            for r in items
        ]
        descuento = float(orden.descuento_monto or 0)
        subtotal = float(orden.subtotal or 0) or (float(orden.total) + descuento - float(orden.propina_monto or 0))
        return {
            "error": False,
            "orden": {
                "id": orden.id,
                "mesa": orden.mesa,
                "mesero": mesero,
                "fecha": fmt_datetime(orden.fecha),
                "subtotal": subtotal,
                "descuento_tipo": orden.descuento_tipo,
                "descuento_valor": float(orden.descuento_valor) if orden.descuento_valor is not None else None,
                "descuento": descuento,
                "propina": float(orden.propina_monto or 0),
                "total": float(orden.total),
                "items": items_data,
            },
        }
