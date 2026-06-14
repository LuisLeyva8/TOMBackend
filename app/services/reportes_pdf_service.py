"""Generates a print-ready HTML page for any report type.

The frontend opens this URL in a new tab so the user can Ctrl+P → Save as PDF.
"""
from datetime import datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.reportes_service import ReportesService


_CSS = """
<style>
  @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700;900&display=swap');
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Inter', sans-serif; font-size: 13px; color: #1e293b; background: #fff; padding: 32px; }
  h1 { font-size: 22px; font-weight: 900; color: #7c3aed; margin-bottom: 4px; }
  h2 { font-size: 15px; font-weight: 700; color: #334155; margin: 20px 0 8px; border-left: 3px solid #7c3aed; padding-left: 8px; }
  .meta { color: #64748b; font-size: 12px; margin-bottom: 20px; }
  .kpi-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; margin-bottom: 24px; }
  .kpi { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px 16px; }
  .kpi-label { font-size: 11px; color: #64748b; text-transform: uppercase; letter-spacing: .05em; }
  .kpi-value { font-size: 20px; font-weight: 900; color: #0f172a; margin-top: 2px; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; margin-bottom: 16px; }
  th { background: #f1f5f9; text-align: left; padding: 8px 10px; font-size: 11px; text-transform: uppercase;
       letter-spacing: .04em; color: #475569; border-bottom: 2px solid #e2e8f0; }
  td { padding: 7px 10px; border-bottom: 1px solid #f1f5f9; color: #334155; }
  tr:last-child td { border-bottom: none; }
  .right { text-align: right; }
  .center { text-align: center; }
  .badge { display: inline-block; padding: 2px 8px; border-radius: 9999px; font-size: 10px; font-weight: 700; }
  .badge-estrella { background: #fef3c7; color: #d97706; }
  .badge-caballo { background: #dbeafe; color: #1d4ed8; }
  .badge-puzzle { background: #ede9fe; color: #7c3aed; }
  .badge-perro { background: #f1f5f9; color: #64748b; }
  .badge-red { background: #fee2e2; color: #dc2626; }
  .badge-green { background: #dcfce7; color: #16a34a; }
  .footer { margin-top: 32px; padding-top: 12px; border-top: 1px solid #e2e8f0;
            font-size: 11px; color: #94a3b8; display: flex; justify-content: space-between; }
  .section-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px;
                 padding: 14px 16px; margin-bottom: 16px; }
  .row-highlight { background: #fef9c3; }
  @media print {
    body { padding: 16px; }
    .kpi-grid { grid-template-columns: repeat(3, 1fr); }
    h2 { break-before: avoid; }
    table { break-inside: avoid; }
  }
</style>
"""


def _fmt(val: Any, prefix: str = "$") -> str:
    try:
        n = float(val or 0)
        return f"{prefix}{n:,.2f}" if prefix else f"{n:,.2f}"
    except (TypeError, ValueError):
        return str(val or "—")


def _fmt_n(val: Any) -> str:
    try:
        return f"{int(val or 0):,}"
    except (TypeError, ValueError):
        return str(val or 0)


def _header(titulo: str, desde: str, hasta: str, tipo: str) -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""<!DOCTYPE html><html lang="es"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Reporte: {titulo}</title>{_CSS}</head><body>
<div style="display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:24px">
  <div>
    <h1>Reporte: {titulo}</h1>
    <div class="meta">Período: <strong>{desde}</strong> al <strong>{hasta}</strong> &nbsp;·&nbsp; Generado: {now}</div>
  </div>
  <div style="font-size:11px;color:#94a3b8;text-align:right">Sistema POS TOM</div>
</div>
"""


def _footer() -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""<div class="footer">
  <span>Sistema POS TOM — Reporte generado el {now}</span>
  <span>Confidencial</span>
</div></body></html>"""


class ReportesPDFService:
    def __init__(self, session: AsyncSession) -> None:
        self._svc = ReportesService(session)

    async def generar_html(self, tipo: str, desde: str | None, hasta: str | None) -> str:
        data = await self._svc.generar(tipo, desde, hasta)
        fd = data.get("fecha_desde", desde or "")
        fh = data.get("fecha_hasta", hasta or "")

        nombres = {
            "ventas": "Ventas Diarias",
            "productos": "Productos Más Vendidos",
            "meseros": "Desempeño de Meseros",
            "mesas": "Utilización de Mesas",
            "mermas": "Mermas (Inventario)",
            "cogs": "Costo de Ventas (COGS)",
            "stock_critico": "Stock Crítico",
            "cancelaciones": "Cancelaciones y Cortesías",
            "arqueo_caja": "Arqueo de Caja",
            "matriz_bc": "Ingeniería de Menú (BC)",
            "ticket_promedio": "Ticket Promedio",
            "mapa_calor": "Mapa de Calor",
            "consumo_interno": "Consumo Interno",
            "todos": "Reporte Completo",
        }
        titulo = nombres.get(tipo, tipo.replace("_", " ").title())
        html = _header(titulo, fd, fh, tipo)
        html += self._kpis(data)
        html += self._seccion(tipo, data)
        html += _footer()
        return html

    def _kpis(self, data: dict[str, Any]) -> str:
        tv = _fmt(data.get("total_ventas", 0))
        to = _fmt_n(data.get("total_ordenes", 0))
        tv_raw = float(data.get("total_ventas") or 0)
        to_raw = int(data.get("total_ordenes") or 0)
        prom = _fmt(tv_raw / to_raw if to_raw > 0 else 0)
        return f"""<div class="kpi-grid">
  <div class="kpi"><div class="kpi-label">Total Ventas</div><div class="kpi-value">{tv}</div></div>
  <div class="kpi"><div class="kpi-label">Total Órdenes</div><div class="kpi-value">{to}</div></div>
  <div class="kpi"><div class="kpi-label">Ticket Promedio</div><div class="kpi-value">{prom}</div></div>
</div>"""

    def _seccion(self, tipo: str, data: dict[str, Any]) -> str:
        parts = []
        if tipo in ("ventas", "todos"):
            parts.append(self._tabla_ventas(data))
        if tipo in ("productos", "todos"):
            parts.append(self._tabla_productos(data))
        if tipo in ("meseros", "todos"):
            parts.append(self._tabla_meseros(data))
        if tipo in ("mesas", "todos"):
            parts.append(self._tabla_mesas(data))
        if tipo in ("mermas", "todos"):
            parts.append(self._tabla_mermas(data))
        if tipo in ("cogs", "todos"):
            parts.append(self._tabla_cogs(data))
        if tipo in ("stock_critico", "todos"):
            parts.append(self._tabla_stock(data))
        if tipo in ("cancelaciones", "todos"):
            parts.append(self._tabla_cancelaciones(data))
        if tipo in ("arqueo_caja", "todos"):
            parts.append(self._tabla_arqueo(data))
        if tipo in ("matriz_bc", "todos"):
            parts.append(self._tabla_bc(data))
        if tipo in ("ticket_promedio", "todos"):
            parts.append(self._tabla_ticket(data))
        if tipo in ("mapa_calor", "todos"):
            parts.append(self._tabla_calor(data))
        if tipo in ("consumo_interno", "todos"):
            parts.append(self._tabla_consumo(data))
        return "\n".join(parts)

    def _tabla_ventas(self, data: dict[str, Any]) -> str:
        rows = data.get("ventas_por_dia", [])
        if not rows:
            return "<h2>Ventas por Día</h2><p style='color:#94a3b8'>Sin datos en el período.</p>"
        filas = "".join(
            f"<tr><td>{r.get('fecha','')}</td><td class='center'>{r.get('num_ordenes',0)}</td>"
            f"<td class='right'>{_fmt(r.get('total',0))}</td></tr>"
            for r in rows
        )
        total = sum(float(r.get("total", 0)) for r in rows)
        ordenes = sum(int(r.get("num_ordenes", 0)) for r in rows)
        return f"""<h2>Ventas por Día</h2>
<table><thead><tr><th>Fecha</th><th class="center">Órdenes</th><th class="right">Total</th></tr></thead>
<tbody>{filas}</tbody>
<tfoot><tr><td><strong>Total</strong></td><td class="center"><strong>{ordenes}</strong></td>
<td class="right"><strong>{_fmt(total)}</strong></td></tr></tfoot></table>"""

    def _tabla_productos(self, data: dict[str, Any]) -> str:
        rows = data.get("productos_top", [])
        if not rows:
            return "<h2>Productos Más Vendidos</h2><p style='color:#94a3b8'>Sin datos en el período.</p>"
        filas = "".join(
            f"<tr><td>{i+1}</td><td>{r.get('nombre','')}</td><td class='center'>{r.get('cantidad',0)}</td>"
            f"<td class='right'>{_fmt(r.get('precio',0))}</td><td class='right'>{_fmt(r.get('total',0))}</td>"
            f"<td class='center'>{r.get('participacion_pct',0):.1f}%</td></tr>"
            for i, r in enumerate(rows)
        )
        return f"""<h2>Productos Más Vendidos</h2>
<table><thead><tr><th>#</th><th>Producto</th><th class="center">Cantidad</th>
<th class="right">Precio Unit.</th><th class="right">Total</th><th class="center">Participación</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_meseros(self, data: dict[str, Any]) -> str:
        rows = data.get("ventas_por_mesero", [])
        if not rows:
            return "<h2>Desempeño de Meseros</h2><p style='color:#94a3b8'>Sin datos en el período.</p>"
        filas = "".join(
            f"<tr><td>{r.get('mesero','')}</td><td class='center'>{r.get('num_ordenes',0)}</td>"
            f"<td class='right'>{_fmt(r.get('total',0))}</td><td class='right'>{_fmt(r.get('ticket_promedio',0))}</td></tr>"
            for r in rows
        )
        return f"""<h2>Desempeño de Meseros</h2>
<table><thead><tr><th>Mesero</th><th class="center">Órdenes</th>
<th class="right">Total Vendido</th><th class="right">Ticket Prom.</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_mesas(self, data: dict[str, Any]) -> str:
        rows = data.get("mesas_utilizacion", [])
        if not rows:
            return "<h2>Utilización de Mesas</h2><p style='color:#94a3b8'>Sin datos en el período.</p>"
        filas = "".join(
            f"<tr><td>Mesa {r.get('mesa','')}</td><td class='center'>{r.get('num_ordenes',0)}</td>"
            f"<td class='center'>{r.get('tiempo_promedio',0)} min</td><td class='right'>{_fmt(r.get('total',0))}</td></tr>"
            for r in rows
        )
        return f"""<h2>Utilización de Mesas</h2>
<table><thead><tr><th>Mesa</th><th class="center">Órdenes</th>
<th class="center">Tiempo Prom.</th><th class="right">Total</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_mermas(self, data: dict[str, Any]) -> str:
        rows = data.get("mermas_data", [])
        total = _fmt(data.get("total_perdido_mermas", 0))
        if not rows:
            return f"<h2>Mermas (Inventario)</h2><p style='color:#94a3b8'>Sin mermas en el período.</p>"
        filas = "".join(
            f"<tr><td>{r.get('fecha','')}</td><td>{r.get('item_nombre','')}</td>"
            f"<td class='center'>{r.get('cantidad',0)}</td><td>{r.get('motivo','')}</td>"
            f"<td class='right' style='color:#dc2626'>{_fmt(r.get('costo_perdido',0))}</td></tr>"
            for r in rows
        )
        return f"""<h2>Mermas (Inventario) — Total pérdida: {total}</h2>
<table><thead><tr><th>Fecha</th><th>Ítem</th><th class="center">Cant.</th>
<th>Motivo</th><th class="right">Pérdida</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_cogs(self, data: dict[str, Any]) -> str:
        cogs = data.get("cogs", {})
        if not cogs:
            return "<h2>Costo de Ventas (COGS)</h2><p style='color:#94a3b8'>Sin datos.</p>"
        rows = data.get("por_producto_cogs") or data.get("por_producto", [])
        filas = "".join(
            f"<tr><td>{r.get('nombre','')}</td><td class='center'>{r.get('cantidad_vendida',0)}</td>"
            f"<td class='right'>{_fmt(r.get('precio_venta',0))}</td><td class='right'>{_fmt(r.get('costo_unitario',0))}</td>"
            f"<td class='right'>{_fmt(r.get('cogs',0))}</td><td class='right'>{_fmt(r.get('margen',0))}</td>"
            f"<td class='right'>{r.get('margen_pct',0):.1f}%</td></tr>"
            for r in rows
        )
        tabla_prod = f"""<table><thead><tr><th>Producto</th><th class="center">Uds. Vendidas</th>
<th class="right">Precio Venta</th><th class="right">Costo Unit.</th>
<th class="right">COGS</th><th class="right">Margen</th><th class="right">Margen %</th></tr></thead>
<tbody>{filas}</tbody></table>""" if rows else ""
        return f"""<h2>Costo de Ventas (COGS)</h2>
<div class="section-box" style="margin-bottom:12px">
  <table style="max-width:400px"><tbody>
    <tr><td>Inventario Inicial (estimado)</td><td class="right">{_fmt(cogs.get('inventario_inicial',0))}</td></tr>
    <tr><td>+ Compras del período</td><td class="right">{_fmt(cogs.get('compras',0))}</td></tr>
    <tr><td>- Inventario Final</td><td class="right">{_fmt(cogs.get('inventario_final',0))}</td></tr>
    <tr class="row-highlight"><td><strong>= Costo de Ventas</strong></td>
        <td class="right"><strong>{_fmt(cogs.get('costo_ventas',0))}</strong></td></tr>
  </tbody></table>
  <div style="margin-top:8px;font-size:12px;color:#64748b">
    Ventas Totales: <strong>{_fmt(data.get('ventas_total',0))}</strong> &nbsp;|&nbsp;
    Margen Bruto: <strong>{_fmt(data.get('margen_bruto',0))}</strong> &nbsp;|&nbsp;
    Margen %: <strong>{data.get('margen_pct',0):.1f}%</strong>
  </div>
</div>{tabla_prod}"""

    def _tabla_stock(self, data: dict[str, Any]) -> str:
        rows = data.get("stock_critico", [])
        if not rows:
            return "<h2>Stock Crítico</h2><p style='color:#16a34a'>✓ No hay ítems en stock crítico.</p>"
        filas = "".join(
            f"<tr><td>{r.get('nombre','')}</td>"
            f"<td class='center' style='color:#dc2626'>{r.get('cantidad',0)} {r.get('unidad_medida','')}</td>"
            f"<td class='center'>{r.get('stock_minimo',0)} {r.get('unidad_medida','')}</td>"
            f"<td class='center' style='color:#dc2626;font-weight:700'>{r.get('diferencia',0)}</td></tr>"
            for r in rows
        )
        return f"""<h2>⚠ Stock Crítico ({len(rows)} ítem(s))</h2>
<table><thead><tr><th>Insumo</th><th class="center">Stock Actual</th>
<th class="center">Mínimo</th><th class="center">Déficit</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_cancelaciones(self, data: dict[str, Any]) -> str:
        canc = data.get("cancelaciones", [])
        cort = data.get("cortesias", [])
        filas_c = "".join(
            f"<tr><td>{r.get('producto','')}</td><td class='center'>{r.get('cantidad',0)}</td>"
            f"<td>{r.get('motivo','')}</td><td class='right' style='color:#dc2626'>{_fmt(r.get('costo',0))}</td>"
            f"<td>{r.get('autorizador','')}</td></tr>"
            for r in canc
        )
        filas_ct = "".join(
            f"<tr><td>{r.get('producto','')}</td><td class='center'>{r.get('cantidad',0)}</td>"
            f"<td>{r.get('mesero','')}</td><td>{r.get('notas','')}</td></tr>"
            for r in cort
        )
        tabla_c = f"""<h2>Cancelaciones ({len(canc)})</h2>
<table><thead><tr><th>Producto</th><th class="center">Cant.</th>
<th>Motivo</th><th class="right">Costo</th><th>Autorizador</th></tr></thead>
<tbody>{filas_c if canc else '<tr><td colspan="5" class="center">Sin cancelaciones.</td></tr>'}</tbody></table>"""
        tabla_ct = f"""<h2>Cortesías ({len(cort)})</h2>
<table><thead><tr><th>Producto</th><th class="center">Cant.</th>
<th>Mesero</th><th>Notas</th></tr></thead>
<tbody>{filas_ct if cort else '<tr><td colspan="4" class="center">Sin cortesías.</td></tr>'}</tbody></table>"""
        return tabla_c + tabla_ct

    def _tabla_arqueo(self, data: dict[str, Any]) -> str:
        rows = data.get("arqueos_caja", [])
        if not rows:
            return "<h2>Arqueo de Caja</h2><p style='color:#94a3b8'>Sin arqueos en el período.</p>"
        filas = "".join(
            f"<tr><td>{r.get('fecha','')}</td><td>{r.get('cajero','')}</td>"
            f"<td class='right'>{_fmt(r.get('venta_esperada',0))}</td>"
            f"<td class='right'>{_fmt(r.get('venta_real',0))}</td>"
            f"<td class='right' style='color:{'#dc2626' if float(r.get('diferencia',0)) < 0 else '#16a34a'}'>"
            f"{_fmt(r.get('diferencia',0))}</td><td>{r.get('tipo','')}</td></tr>"
            for r in rows
        )
        return f"""<h2>Arqueo de Caja</h2>
<table><thead><tr><th>Fecha</th><th>Cajero</th><th class="right">Esperado</th>
<th class="right">Real</th><th class="right">Diferencia</th><th>Tipo</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_bc(self, data: dict[str, Any]) -> str:
        rows = data.get("matriz_bc", [])
        if not rows:
            return "<h2>Ingeniería de Menú (BC)</h2><p style='color:#94a3b8'>Sin datos.</p>"
        badge_map = {
            "Estrella": "badge-estrella", "Caballo": "badge-caballo",
            "Puzzle": "badge-puzzle", "Perro": "badge-perro",
        }

        def _bc_fila(r: dict) -> str:
            cat = r.get("categoria_bc", "")
            cls = badge_map.get(cat, "badge-perro")
            return (
                f"<tr><td>{r.get('nombre', '')}</td>"
                f"<td><span class='badge {cls}'>{cat}</span></td>"
                f"<td class='center'>{r.get('cantidad', 0)}</td>"
                f"<td class='right'>{_fmt(r.get('rentabilidad_total', 0))}</td></tr>"
            )

        filas = "".join(_bc_fila(r) for r in rows)
        return f"""<h2>Ingeniería de Menú (Boston Consulting)</h2>
<table><thead><tr><th>Producto</th><th>Categoría BC</th>
<th class="center">Ventas (uds.)</th><th class="right">Rentabilidad Total</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_ticket(self, data: dict[str, Any]) -> str:
        tp = data.get("ticket_promedio_data", {})
        if not tp:
            return "<h2>Ticket Promedio</h2><p style='color:#94a3b8'>Sin datos.</p>"
        return f"""<h2>Ticket Promedio</h2>
<div class="kpi-grid">
  <div class="kpi"><div class="kpi-label">Venta Total</div><div class="kpi-value">{_fmt(tp.get('venta_total',0))}</div></div>
  <div class="kpi"><div class="kpi-label">Total Órdenes</div><div class="kpi-value">{_fmt_n(tp.get('total_ordenes',0))}</div></div>
  <div class="kpi"><div class="kpi-label">Ticket Promedio</div><div class="kpi-value" style="color:#16a34a">{_fmt(tp.get('ticket_promedio',0))}</div></div>
</div>"""

    def _tabla_calor(self, data: dict[str, Any]) -> str:
        rows = data.get("mapa_calor", [])
        if not rows:
            return "<h2>Mapa de Calor</h2><p style='color:#94a3b8'>Sin datos.</p>"
        max_ord = max((int(r.get("ordenes", 0)) for r in rows), default=1) or 1

        def _calor_fila(r: dict) -> str:
            hora = r.get("hora", 0)
            ordenes = int(r.get("ordenes", 0))
            ventas = r.get("ventas", 0)
            pct = int(ordenes / max_ord * 100)
            return (
                f"<tr><td class='center'><strong>{hora:02d}:00</strong></td>"
                f"<td class='center'>{ordenes}</td>"
                f"<td><div style='background:#e2e8f0;border-radius:4px;height:10px;width:100%'>"
                f"<div style='background:#f97316;height:10px;border-radius:4px;width:{pct}%'>"
                f"</div></div></td>"
                f"<td class='right'>{_fmt(ventas)}</td></tr>"
            )

        filas = "".join(_calor_fila(r) for r in rows)
        return f"""<h2>Mapa de Calor — Actividad por Hora</h2>
<table><thead><tr><th class="center">Hora</th><th class="center">Órdenes</th>
<th>Intensidad</th><th class="right">Ventas ($)</th></tr></thead>
<tbody>{filas}</tbody></table>"""

    def _tabla_consumo(self, data: dict[str, Any]) -> str:
        ci = data.get("consumo_interno", {})
        detalle = ci.get("detalle", []) if ci else []
        total = ci.get("total_consumo", 0) if ci else 0
        if not detalle:
            return "<h2>Consumo Interno</h2><p style='color:#94a3b8'>Sin consumo interno registrado.</p>"
        filas = "".join(
            f"<tr><td class='center'>#{r.get('orden_id','')}</td><td>{r.get('fecha','')}</td>"
            f"<td>{r.get('asignado_a','')}</td><td>{r.get('notas','')}</td>"
            f"<td class='right'>{_fmt(r.get('total',0))}</td></tr>"
            for r in detalle
        )
        return f"""<h2>Consumo Interno — Total: {_fmt(total)}</h2>
<table><thead><tr><th class="center">Orden</th><th>Fecha</th>
<th>Asignado a</th><th>Notas</th><th class="right">Monto</th></tr></thead>
<tbody>{filas}</tbody></table>"""
