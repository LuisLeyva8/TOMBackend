from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.serialization import fmt_datetime
from app.core.timeutils import today_mx
from app.domain.exceptions import NotFoundError
from app.repositories.reportes_repository import ReportesRepository


def _parse_rango(inicio_str: str | None, fin_str: str | None) -> tuple[datetime, datetime, str, str]:
    hoy = today_mx()
    try:
        inicio_d = date.fromisoformat(inicio_str) if inicio_str else hoy
    except ValueError:
        inicio_d = hoy
    try:
        fin_d = date.fromisoformat(fin_str) if fin_str else hoy
    except ValueError:
        fin_d = hoy
    inicio_dt = datetime.combine(inicio_d, datetime.min.time())
    fin_dt = datetime.combine(fin_d, datetime.max.time().replace(microsecond=0)) + timedelta(seconds=1)
    return inicio_dt, fin_dt, str(inicio_d), str(fin_d)


class ReportesService:
    def __init__(self, session: AsyncSession) -> None:
        self._repo = ReportesRepository(session)

    async def generar(self, tipo: str, inicio_str: str | None, fin_str: str | None) -> dict[str, Any]:
        inicio, fin, desde, hasta = _parse_rango(inicio_str, fin_str)

        if tipo == "ventas":
            return await self._ventas(inicio, fin, desde, hasta)
        if tipo == "productos":
            return await self._productos(inicio, fin, desde, hasta)
        if tipo == "meseros":
            return await self._meseros(inicio, fin, desde, hasta)
        if tipo == "mesas":
            return await self._mesas(inicio, fin, desde, hasta)
        if tipo == "mermas":
            return await self._mermas(inicio, fin, desde, hasta)
        if tipo == "cogs":
            return await self._cogs(inicio, fin, desde, hasta)
        if tipo == "stock_critico":
            return await self._stock_critico(desde, hasta)
        if tipo == "cancelaciones":
            return await self._cancelaciones(inicio, fin, desde, hasta)
        if tipo == "arqueo_caja":
            return await self._arqueo_caja(inicio, fin, desde, hasta)
        if tipo == "matriz_bc":
            return await self._matriz_bc(inicio, fin, desde, hasta)
        if tipo == "ticket_promedio":
            return await self._ticket_promedio(inicio, fin, desde, hasta)
        if tipo == "mapa_calor":
            return await self._mapa_calor(inicio, fin, desde, hasta)
        if tipo == "consumo_interno":
            return await self._consumo_interno(inicio, fin, desde, hasta)
        if tipo == "todos":
            return await self._todos(inicio, fin, desde, hasta)
        return {"success": False, "error": True, "message": f"Tipo de reporte '{tipo}' no reconocido"}

    async def _ventas(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.ordenes_venta(inicio, fin)

        por_dia: dict[str, dict[str, Any]] = {}
        por_hora: dict[int, dict[str, Any]] = {h: {"hora": h, "ordenes": 0, "ventas": 0.0} for h in range(24)}
        por_metodo: dict[str, float] = {}
        total = Decimal("0")

        for r in rows:
            dia = str(r.fecha.date()) if r.fecha else "?"
            if dia not in por_dia:
                por_dia[dia] = {"fecha": dia, "num_ordenes": 0, "total": 0.0}
            por_dia[dia]["num_ordenes"] += 1
            por_dia[dia]["total"] = round(por_dia[dia]["total"] + float(r.total), 2)
            total += Decimal(str(r.total))

            if r.fecha:
                h = r.fecha.hour
                por_hora[h]["ordenes"] += 1
                por_hora[h]["ventas"] = round(por_hora[h]["ventas"] + float(r.total), 2)

            metodo = r.metodo_pago or "Sin especificar"
            por_metodo[metodo] = round(por_metodo.get(metodo, 0.0) + float(r.total), 2)

        ventas_por_dia = [v for _, v in sorted(por_dia.items())]
        num_ordenes = len(rows)

        return {
            "success": True,
            "error": False,
            "tipo": "ventas",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": float(total),
            "total_ordenes": num_ordenes,
            "ventas_por_dia": ventas_por_dia,
            "por_hora": list(por_hora.values()),
            "por_metodo_pago": [{"metodo": k, "total": v} for k, v in sorted(por_metodo.items(), key=lambda x: -x[1])],
        }

    async def _productos(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.productos_top(inicio, fin)
        total_cantidad = sum(int(r.cantidad) for r in rows)
        productos_top = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "cantidad": int(r.cantidad),
                "precio": float(r.precio),
                "total": float(r.total),
                "participacion_pct": round((int(r.cantidad) / total_cantidad * 100) if total_cantidad > 0 else 0, 1),
            }
            for r in rows
        ]
        return {
            "success": True,
            "error": False,
            "tipo": "productos",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": sum(p["total"] for p in productos_top),
            "total_ordenes": total_cantidad,
            "productos_top": productos_top,
        }

    async def _meseros(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.ventas_por_mesero(inicio, fin)
        ventas_por_mesero = [
            {
                "mesero_id": r.mesero_id,
                "mesero": r.mesero,
                "num_ordenes": int(r.num_ordenes),
                "total": float(r.total),
                "ticket_promedio": round(float(r.total) / int(r.num_ordenes), 2) if int(r.num_ordenes) > 0 else 0.0,
            }
            for r in rows
        ]
        total_ventas = sum(m["total"] for m in ventas_por_mesero)
        total_ordenes = sum(m["num_ordenes"] for m in ventas_por_mesero)
        return {
            "success": True,
            "error": False,
            "tipo": "meseros",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": total_ventas,
            "total_ordenes": total_ordenes,
            "ventas_por_mesero": ventas_por_mesero,
        }

    async def _mesas(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.ordenes_mesas(inicio, fin)
        por_mesa: dict[str, dict[str, Any]] = {}
        for r in rows:
            mesa = r.mesa or "Sin mesa"
            if mesa not in por_mesa:
                por_mesa[mesa] = {"mesa": mesa, "num_ordenes": 0, "total": 0.0, "tiempo_total_min": 0}
            por_mesa[mesa]["num_ordenes"] += 1
            por_mesa[mesa]["total"] = round(por_mesa[mesa]["total"] + float(r.total), 2)
            if r.fecha and r.fecha_completado:
                minutos = int((r.fecha_completado - r.fecha).total_seconds() // 60)
                if minutos >= 0:
                    por_mesa[mesa]["tiempo_total_min"] += minutos

        mesas_utilizacion = []
        for d in por_mesa.values():
            n = d["num_ordenes"]
            d["tiempo_promedio"] = round(d["tiempo_total_min"] / n) if n else 0
            del d["tiempo_total_min"]
            mesas_utilizacion.append(d)

        mesas_utilizacion.sort(key=lambda x: -x["num_ordenes"])
        total_ventas = sum(m["total"] for m in mesas_utilizacion)
        total_ordenes = sum(m["num_ordenes"] for m in mesas_utilizacion)
        return {
            "success": True,
            "error": False,
            "tipo": "mesas",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": total_ventas,
            "total_ordenes": total_ordenes,
            "mesas_utilizacion": mesas_utilizacion,
        }

    async def _mermas(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.mermas(inicio, fin)
        mermas_data = [
            {
                "id": r.id,
                "item_nombre": r.item_nombre,
                "cantidad": float(r.cantidad),
                "motivo": r.motivo,
                "costo_perdido": float(r.costo_perdido) if r.costo_perdido else 0.0,
                "fecha": str(r.fecha_registro.date()) if r.fecha_registro else "",
            }
            for r in rows
        ]
        total_perdido_mermas = round(sum(d["costo_perdido"] for d in mermas_data), 2)
        return {
            "success": True,
            "error": False,
            "tipo": "mermas",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": 0,
            "total_ordenes": len(mermas_data),
            "mermas_data": mermas_data,
            "total_perdido_mermas": total_perdido_mermas,
        }

    async def _cogs(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        costos = await self._repo.costos_receta()
        rows = await self._repo.productos_top(inicio, fin)
        valor_inventario = float(await self._repo.inventario_valor_total())
        compras = float(await self._repo.movimientos_valor("entrada", inicio, fin))
        mermas_costo = float(await self._repo.movimientos_valor("merma", inicio, fin))

        por_producto = []
        ventas_total = 0.0
        costo_ventas = 0.0
        for r in rows:
            costo_unit = float(costos.get(r.id, Decimal("0")))
            ingreso = float(r.precio) * int(r.cantidad)
            cogs_item = costo_unit * int(r.cantidad)
            margen_item = ingreso - cogs_item
            ventas_total += ingreso
            costo_ventas += cogs_item
            por_producto.append({
                "nombre": r.nombre,
                "cantidad_vendida": int(r.cantidad),
                "precio_venta": float(r.precio),
                "costo_unitario": costo_unit,
                "cogs": round(cogs_item, 2),
                "margen": round(margen_item, 2),
                "margen_pct": round((margen_item / ingreso * 100) if ingreso > 0 else 0, 1),
            })

        margen_bruto = ventas_total - costo_ventas
        margen_pct = round((margen_bruto / ventas_total * 100) if ventas_total > 0 else 0, 2)

        # Approximate inventory waterfall: ending = current snapshot
        inventario_final = valor_inventario
        inventario_inicial = max(0.0, inventario_final + costo_ventas - compras + mermas_costo)

        return {
            "success": True,
            "error": False,
            "tipo": "cogs",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": round(ventas_total, 2),
            "total_ordenes": len(rows),
            "cogs": {
                "inventario_inicial": round(inventario_inicial, 2),
                "compras": round(compras, 2),
                "inventario_final": round(inventario_final, 2),
                "costo_ventas": round(costo_ventas, 2),
            },
            "ventas_total": round(ventas_total, 2),
            "costo_total": round(costo_ventas, 2),
            "margen_bruto": round(margen_bruto, 2),
            "margen_pct": margen_pct,
            "por_producto": por_producto,
        }

    async def _stock_critico(self, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.stock_critico()
        stock_critico = [
            {
                "id": r.id,
                "nombre": r.nombre,
                "cantidad": float(r.cantidad),
                "stock_minimo": float(r.stock_minimo) if r.stock_minimo else 0.0,
                "unidad_medida": r.unidad_medida,
                "diferencia": round(float(r.cantidad) - (float(r.stock_minimo) if r.stock_minimo else 0.0), 2),
            }
            for r in rows
        ]
        return {
            "success": True,
            "error": False,
            "tipo": "stock_critico",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": 0,
            "total_ordenes": len(stock_critico),
            "stock_critico": stock_critico,
        }

    async def _cancelaciones(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.cancelaciones(inicio, fin)
        cortesias = await self._repo.cortesias_detalle(inicio, fin)

        cancelaciones = [
            {
                "id": r.id,
                "producto": r.producto,
                "cantidad": int(r.cantidad),
                "motivo": r.motivo or "Sin motivo",
                "autorizador": r.autorizador,
                "fecha": str(r.fecha.date()) if r.fecha else "",
                "precio": float(r.precio),
                "costo": round(float(r.precio) * int(r.cantidad), 2),
            }
            for r in rows
        ]
        cortesias_data = [
            {
                "producto": c.producto,
                "cantidad": int(c.cantidad),
                "mesero": c.mesero,
                "notas": c.notas or "",
            }
            for c in cortesias
        ]
        total_cancelado = sum(c["costo"] for c in cancelaciones)
        return {
            "success": True,
            "error": False,
            "tipo": "cancelaciones",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": total_cancelado,
            "total_ordenes": len(cancelaciones),
            "cancelaciones": cancelaciones,
            "cortesias": cortesias_data,
        }

    async def _arqueo_caja(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.arqueos_caja(inicio, fin)
        arqueos_caja = [
            {
                "id": r.id,
                "cajero": r.cajero,
                "fecha": str(r.fecha.date()) if r.fecha else "",
                "venta_esperada": float(r.monto_total) if r.monto_total else 0.0,
                "venta_real": float(r.monto_real) if r.monto_real else 0.0,
                "diferencia": round(float(r.monto_real or 0) - float(r.monto_total or 0), 2),
                "tipo": r.tipo,
            }
            for r in rows
        ]
        return {
            "success": True,
            "error": False,
            "tipo": "arqueo_caja",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": sum(a["venta_esperada"] for a in arqueos_caja),
            "total_ordenes": len(arqueos_caja),
            "arqueos_caja": arqueos_caja,
        }

    async def _matriz_bc(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.ventas_producto_bc(inicio, fin)
        costos = await self._repo.costos_receta()
        if not rows:
            return {
                "success": True,
                "error": False,
                "tipo": "matriz_bc",
                "fecha_desde": desde,
                "fecha_hasta": hasta,
                "total_ventas": 0,
                "total_ordenes": 0,
                "matriz_bc": [],
            }

        media_ventas = sum(int(r.cantidad_vendida) for r in rows) / len(rows)
        ingresos = [float(r.precio) * int(r.cantidad_vendida) for r in rows]
        media_ingreso = sum(ingresos) / len(rows)

        matriz_bc = []
        for i, r in enumerate(rows):
            ingreso = ingresos[i]
            costo = float(costos.get(r.id, Decimal("0"))) * int(r.cantidad_vendida)
            rentabilidad_total = ingreso - costo
            alta_popularidad = int(r.cantidad_vendida) >= media_ventas
            alto_margen = ingreso >= media_ingreso

            if alta_popularidad and alto_margen:
                categoria_bc = "Estrella"
            elif alta_popularidad:
                categoria_bc = "Caballo"
            elif alto_margen:
                categoria_bc = "Puzzle"
            else:
                categoria_bc = "Perro"

            matriz_bc.append({
                "id": r.id,
                "nombre": r.nombre,
                "precio": float(r.precio),
                "cantidad": int(r.cantidad_vendida),
                "rentabilidad_total": round(rentabilidad_total, 2),
                "categoria_bc": categoria_bc,
            })

        return {
            "success": True,
            "error": False,
            "tipo": "matriz_bc",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": round(sum(ingresos), 2),
            "total_ordenes": sum(int(r.cantidad_vendida) for r in rows),
            "matriz_bc": matriz_bc,
        }

    async def _ticket_promedio(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        total, conteo = await self._repo.ticket_promedio(inicio, fin)
        promedio = float(total) / conteo if conteo else 0.0
        return {
            "success": True,
            "error": False,
            "tipo": "ticket_promedio",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": float(total),
            "total_ordenes": conteo,
            "ticket_promedio_data": {
                "venta_total": float(total),
                "total_ordenes": conteo,
                "ticket_promedio": round(promedio, 2),
            },
        }

    async def _mapa_calor(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.ordenes_mapa_calor(inicio, fin)
        calor: dict[int, dict[str, Any]] = {
            h: {"hora": h, "ordenes": 0, "ventas": 0.0} for h in range(24)
        }
        for r in rows:
            if r.fecha:
                h = r.fecha.hour
                calor[h]["ordenes"] += 1
                calor[h]["ventas"] = round(calor[h]["ventas"] + float(r.total), 2)

        mapa_calor = list(calor.values())
        return {
            "success": True,
            "error": False,
            "tipo": "mapa_calor",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": sum(h["ventas"] for h in mapa_calor),
            "total_ordenes": len(rows),
            "mapa_calor": mapa_calor,
        }

    async def _consumo_interno(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        rows = await self._repo.consumo_interno(inicio, fin)
        detalle = [
            {
                "orden_id": r.id,
                "fecha": str(r.fecha.date()) if r.fecha else "",
                "asignado_a": r.usuario or "Desconocido",
                "notas": r.comentarios or "",
                "total": float(r.total),
            }
            for r in rows
        ]
        total_consumo = round(sum(d["total"] for d in detalle), 2)
        return {
            "success": True,
            "error": False,
            "tipo": "consumo_interno",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": total_consumo,
            "total_ordenes": len(detalle),
            "consumo_interno": {
                "detalle": detalle,
                "total_consumo": total_consumo,
            },
        }

    async def _todos(self, inicio: datetime, fin: datetime, desde: str, hasta: str) -> dict[str, Any]:
        resultados = {}
        tipos = (
            "ventas", "productos", "meseros", "mesas", "mermas",
            "cogs", "stock_critico", "cancelaciones", "arqueo_caja",
            "matriz_bc", "ticket_promedio", "mapa_calor", "consumo_interno",
        )
        for tipo in tipos:
            resultados[tipo] = await self.generar(tipo, desde, hasta)

        # Flatten all data arrays into the top-level response
        todos = {
            "success": True,
            "error": False,
            "tipo": "todos",
            "fecha_desde": desde,
            "fecha_hasta": hasta,
            "total_ventas": resultados["ventas"].get("total_ventas", 0),
            "total_ordenes": resultados["ventas"].get("total_ordenes", 0),
            "ventas_por_dia": resultados["ventas"].get("ventas_por_dia", []),
            "por_hora": resultados["ventas"].get("por_hora", []),
            "por_metodo_pago": resultados["ventas"].get("por_metodo_pago", []),
            "productos_top": resultados["productos"].get("productos_top", []),
            "ventas_por_mesero": resultados["meseros"].get("ventas_por_mesero", []),
            "mesas_utilizacion": resultados["mesas"].get("mesas_utilizacion", []),
            "mermas_data": resultados["mermas"].get("mermas_data", []),
            "total_perdido_mermas": resultados["mermas"].get("total_perdido_mermas", 0),
            "cogs": resultados["cogs"].get("cogs"),
            "por_producto_cogs": resultados["cogs"].get("por_producto", []),
            "stock_critico": resultados["stock_critico"].get("stock_critico", []),
            "cancelaciones": resultados["cancelaciones"].get("cancelaciones", []),
            "cortesias": resultados["cancelaciones"].get("cortesias", []),
            "arqueos_caja": resultados["arqueo_caja"].get("arqueos_caja", []),
            "matriz_bc": resultados["matriz_bc"].get("matriz_bc", []),
            "ticket_promedio_data": resultados["ticket_promedio"].get("ticket_promedio_data"),
            "mapa_calor": resultados["mapa_calor"].get("mapa_calor", []),
            "consumo_interno": resultados["consumo_interno"].get("consumo_interno"),
            "reportes": resultados,
        }
        return todos

    async def ticket(self, orden_id: int) -> dict[str, Any]:
        orden = await self._repo.get_orden(orden_id)
        if orden is None:
            raise NotFoundError("Orden no encontrada", body={"error": True, "message": "Orden no encontrada"})
        items = await self._repo.items_ticket(orden_id)
        mods_map = await self._repo.modificadores_de_items([r.item_id for r in items])
        mesero_nombre = await self._repo.nombre_de_usuario(orden.mesero_id)
        negocio = await self._repo.first_negocio()
        facturacion = await self._repo.factura_activa_de_orden(orden_id)
        await self._repo.marcar_ticket_generado(orden_id)
        await self._repo.commit()

        items_data = [
            {
                "cantidad": r.cantidad,
                "producto_nombre": r.producto_nombre,
                "producto_precio": float(r.producto_precio) if r.producto_precio else 0.0,
                "notas": r.notas,
                "promo_id": r.promo_id,
                "descuento_tipo": r.descuento_tipo,
                "descuento_valor": float(r.descuento_valor) if r.descuento_valor is not None else None,
                "descuento_monto": float(r.descuento_monto or 0),
                "modificadores": mods_map.get(r.item_id, []),
            }
            for r in items
        ]

        descuento = float(orden.descuento_monto or 0)
        propina = float(orden.propina_monto or 0)
        total = float(orden.total)
        subtotal_con_iva = float(orden.subtotal or 0) or (total + descuento - propina)

        total_descuentos_item = sum(it["descuento_monto"] for it in items_data)
        total_ahorro = descuento + total_descuentos_item
        total_promociones = sum(
            float(it["producto_precio"]) * it["cantidad"]
            for it in items_data if it["promo_id"]
        )

        negocio_data = {
            "nombre": negocio.nombre if negocio else "",
            "razon_social": (negocio.razon_social or "") if negocio else "",
            "rfc": (negocio.rfc or "") if negocio else "",
            "direccion": (negocio.direccion or "") if negocio else "",
            "telefono": (negocio.telefono or "") if negocio else "",
            "logo": (negocio.logo or "") if negocio else "",
        } if negocio else {}

        facturacion_data: dict[str, Any] | None = None
        if facturacion and facturacion.qr_enabled:
            facturacion_data = {
                "token": facturacion.token,
                "qr_enabled": facturacion.qr_enabled,
            }

        return {
            "error": False,
            "orden": {
                "id": orden.id,
                "mesa": orden.mesa,
                "personas": orden.personas or 1,
                "mesero": mesero_nombre,
                "fecha": fmt_datetime(orden.fecha),
                "fecha_completado": fmt_datetime(orden.fecha_completado) if orden.fecha_completado else fmt_datetime(orden.fecha),
                "subtotal": subtotal_con_iva,
                "descuento_tipo": orden.descuento_tipo,
                "descuento_valor": float(orden.descuento_valor) if orden.descuento_valor is not None else None,
                "descuento": descuento,
                "total_ahorro": total_ahorro,
                "total_promociones": total_promociones,
                "propina": propina,
                "total": total,
                "pagos_detalle": orden.pagos_detalle or [],
                "items": items_data,
                "negocio": negocio_data,
                "facturacion": facturacion_data,
            },
        }
