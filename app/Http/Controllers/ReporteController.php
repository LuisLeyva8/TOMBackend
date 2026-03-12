<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Schema;
use Carbon\Carbon;

class ReporteController extends Controller
{
    private function isAdmin($user) {
        return $user->categoria_id == 1; // Admin
    }

    // GET /api/reportes
    public function generar(Request $request)
    {
        $user = $request->user();
        if (!$this->isAdmin($user)) {
            return response()->json(['success' => false, 'message' => 'No tienes permiso para ver reportes'], 403);
        }

        $fecha_desde = $request->input('desde', Carbon::today()->subDays(7)->toDateString());
        $fecha_hasta = $request->input('hasta', Carbon::today()->toDateString());
        $tipo_reporte = $request->input('tipo', 'ventas');

        if (!preg_match('/^\d{4}-\d{2}-\d{2}$/', $fecha_desde) || !preg_match('/^\d{4}-\d{2}-\d{2}$/', $fecha_hasta)) {
            return response()->json(['success' => false, 'message' => 'Formato de fecha inválido.']);
        }

        $response = [
            'success' => true,
            'fecha_desde' => $fecha_desde,
            'fecha_hasta' => $fecha_hasta,
        ];

        try {
            switch ($tipo_reporte) {
                case 'ventas': $this->cargarVentas($fecha_desde, $fecha_hasta, $response); break;
                case 'productos': $this->cargarProductos($fecha_desde, $fecha_hasta, $response); break;
                case 'meseros': $this->cargarMeseros($fecha_desde, $fecha_hasta, $response); break;
                case 'mesas': $this->cargarMesas($fecha_desde, $fecha_hasta, $response); break;
                
                // Nuevos reportes: Control de inventarios y costos
                case 'mermas': $this->cargarMermas($fecha_desde, $fecha_hasta, $response); break;
                case 'cogs': $this->cargarCOGS($fecha_desde, $fecha_hasta, $response); break;
                case 'stock_critico': $this->cargarStockCritico($response); break;
                
                // Nuevos reportes: Auditoría y seguridad
                case 'cancelaciones': $this->cargarCancelaciones($fecha_desde, $fecha_hasta, $response); break;
                case 'arqueo_caja': $this->cargarArqueosCaja($fecha_desde, $fecha_hasta, $response); break;
                
                // Nuevos reportes: Inteligencia de Negocio
                case 'matriz_bc': $this->cargarMatrizBC($fecha_desde, $fecha_hasta, $response); break;
                case 'ticket_promedio': $this->cargarTicketPromedio($fecha_desde, $fecha_hasta, $response); break;
                case 'mapa_calor': $this->cargarMapaCalor($fecha_desde, $fecha_hasta, $response); break;
                
                // Nuevos reportes: Eficiencia Operativa
                case 'consumo_interno': $this->cargarConsumoInterno($fecha_desde, $fecha_hasta, $response); break;

                case 'todos':
                    $this->cargarVentas($fecha_desde, $fecha_hasta, $response);
                    $this->cargarProductos($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMeseros($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMesas($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMermas($fecha_desde, $fecha_hasta, $response);
                    $this->cargarCOGS($fecha_desde, $fecha_hasta, $response);
                    $this->cargarStockCritico($response);
                    $this->cargarCancelaciones($fecha_desde, $fecha_hasta, $response);
                    $this->cargarArqueosCaja($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMatrizBC($fecha_desde, $fecha_hasta, $response);
                    $this->cargarTicketPromedio($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMapaCalor($fecha_desde, $fecha_hasta, $response);
                    $this->cargarConsumoInterno($fecha_desde, $fecha_hasta, $response);
                    break;
                default:
                    return response()->json(['success' => false, 'message' => 'Tipo de reporte no válido']);
            }

            return response()->json($response);

        } catch (\Exception $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage(), 'line' => $e->getLine()]);
        }
    }

    // GET /api/reporte_directo.php
    public function exportarPDF(Request $request)
    {
        $tipo_reporte = $request->input('tipo', 'ventas');

        if ($tipo_reporte === 'ticket') {
            return $this->generarTicketHtml($request);
        }

        $fecha_desde = $request->input('desde', Carbon::today()->subDays(7)->toDateString());
        $fecha_hasta = $request->input('hasta', Carbon::today()->toDateString());

        $data = ['success' => true];
        switch ($tipo_reporte) {
            case 'ventas': $this->cargarVentas($fecha_desde, $fecha_hasta, $data); break;
            case 'productos': $this->cargarProductos($fecha_desde, $fecha_hasta, $data); break;
            case 'meseros': $this->cargarMeseros($fecha_desde, $fecha_hasta, $data); break;
            case 'mesas': $this->cargarMesas($fecha_desde, $fecha_hasta, $data); break;
            case 'todos':
                $this->cargarVentas($fecha_desde, $fecha_hasta, $data);
                $this->cargarProductos($fecha_desde, $fecha_hasta, $data);
                $this->cargarMeseros($fecha_desde, $fecha_hasta, $data);
                $this->cargarMesas($fecha_desde, $fecha_hasta, $data);
                $this->cargarMermas($fecha_desde, $fecha_hasta, $data);
                $this->cargarCOGS($fecha_desde, $fecha_hasta, $data);
                $this->cargarStockCritico($data);
                $this->cargarCancelaciones($fecha_desde, $fecha_hasta, $data);
                $this->cargarArqueosCaja($fecha_desde, $fecha_hasta, $data);
                $this->cargarMatrizBC($fecha_desde, $fecha_hasta, $data);
                $this->cargarTicketPromedio($fecha_desde, $fecha_hasta, $data);
                $this->cargarMapaCalor($fecha_desde, $fecha_hasta, $data);
                $this->cargarConsumoInterno($fecha_desde, $fecha_hasta, $data);
                break;
        }

        $html = "<html><head><title>Reporte ServiCore</title><style>
            body { font-family: Arial, sans-serif; padding: 40px; color: #333; }
            h1 { color: #1e293b; border-bottom: 2px solid #f97316; padding-bottom: 10px; }
            .kpi { display: flex; gap: 20px; margin-bottom: 30px; }
            .kpi-card { background: #f8fafc; padding: 15px; border-radius: 8px; border: 1px solid #e2e8f0; flex: 1; }
            table { width: 100%; border-collapse: collapse; margin-top: 20px; }
            th { background: #f1f5f9; text-align: left; padding: 12px; font-size: 13px; text-transform: uppercase; }
            td { padding: 12px; border-bottom: 1px solid #e2e8f0; font-size: 14px; }
            .monto { text-align: right; font-weight: bold; }
            .footer { margin-top: 50px; font-size: 11px; color: #94a3b8; text-align: center; }
            @media print { .no-print { display: none; } }
        </style></head><body onload='window.print()'>
            <div class='no-print' style='background: #fff3cd; padding: 10px; margin-bottom: 20px; text-align: center; border: 1px solid #ffeeba;'>
                Presione <b>Ctrl + P</b> si el diálogo de impresión no aparece. Seleccione 'Guardar como PDF' como destino.
            </div>
            <h1>Reporte de " . ucfirst($tipo_reporte) . "</h1>
            <p>Período: " . Carbon::parse($fecha_desde)->format('d/m/Y') . " - " . Carbon::parse($fecha_hasta)->format('d/m/Y') . "</p>
            
            <div class='kpi'>";
        if (isset($data['total_ventas'])) {
            $html .= "<div class='kpi-card'><b>Total Ventas:</b><br>$" . number_format($data['total_ventas'], 2) . "</div>";
            $html .= "<div class='kpi-card'><b>Total Órdenes:</b><br>" . ($data['total_ordenes'] ?? 0) . "</div>";
        }
        $html .= "</div>";

        if ($tipo_reporte == 'ventas' || $tipo_reporte == 'todos') {
            $html .= "<h2>Ventas Diarias</h2><table><thead><tr><th>Fecha</th><th>Órdenes</th><th>Total</th></tr></thead><tbody>";
            foreach (($data['ventas_por_dia'] ?? []) as $v) {
                $html .= "<tr><td>{$v['fecha']}</td><td style='text-align:center;'>{$v['num_ordenes']}</td><td class='monto'>$" . number_format($v['total'], 2) . "</td></tr>";
            }
            $html .= "</tbody></table>";
        }

        if ($tipo_reporte == 'productos' || $tipo_reporte == 'todos') {
            $html .= "<h2>Productos más vendidos</h2><table><thead><tr><th>Producto</th><th>Cantidad</th><th>Precio</th><th>Total</th></tr></thead><tbody>";
            foreach (($data['productos_top'] ?? []) as $p) {
                $html .= "<tr><td>{$p['nombre']}</td><td style='text-align:center;'>{$p['cantidad']}</td><td class='monto'>$" . number_format($p['precio'], 2) . "</td><td class='monto'>$" . number_format($p['total'], 2) . "</td></tr>";
            }
            $html .= "</tbody></table>";
        }

        if ($tipo_reporte == 'meseros' || $tipo_reporte == 'todos') {
            $html .= "<h2>Rendimiento de Meseros</h2><table><thead><tr><th>Mesero</th><th>Órdenes</th><th>Total</th></tr></thead><tbody>";
            foreach (($data['ventas_por_mesero'] ?? []) as $m) {
                $html .= "<tr><td>{$m['mesero']}</td><td style='text-align:center;'>{$m['num_ordenes']}</td><td class='monto'>$" . number_format($m['total'], 2) . "</td></tr>";
            }
            $html .= "</tbody></table>";
        }

        if ($tipo_reporte == 'mesas' || $tipo_reporte == 'todos') {
            $html .= "<h2>Utilización de Mesas</h2><table><thead><tr><th>Mesa</th><th>Usos</th><th>Tiempo Prom.</th><th>Total</th></tr></thead><tbody>";
            foreach (($data['mesas_utilizacion'] ?? []) as $m) {
                $html .= "<tr><td>Mesa {$m['mesa']}</td><td style='text-align:center;'>{$m['num_ordenes']}</td><td style='text-align:center;'>{$m['tiempo_promedio']} min</td><td class='monto'>$" . number_format($m['total'], 2) . "</td></tr>";
            }
            $html .= "</tbody></table>";
        }

        $html .= "<div class='footer'>Generado por ServiCore - " . Carbon::now()->format('d/m/Y H:i') . "</div></body></html>";

        return response($html);
    }

    private function generarTicketHtml(Request $request)
    {
        $orden_id = $request->input('id');
        if (!$orden_id || !is_numeric($orden_id)) {
            return response("Error: ID de orden inválido", 400);
        }

        // Obtener método de pago desde el parámetro (puede venir de JS)
        $metodo_pago = $request->input('metodo_pago');

        // --- SOLO GUARDAR EL MÉTODO DE PAGO LA PRIMERA VEZ ---
        $orden_db = DB::table('ordenes')->where('id', $orden_id)->first();
        if (!$orden_db) {
            return response("Error: La orden no existe", 404);
        }

        $metodo_pago_db = $orden_db->metodo_pago;

        if ($metodo_pago_db === null || $metodo_pago_db === '' || strtolower($metodo_pago_db) === 'no especificado') {
            if ($metodo_pago) {
                DB::table('ordenes')->where('id', $orden_id)->update([
                    'ticket_generado' => 1,
                    'metodo_pago' => $metodo_pago
                ]);
                $metodo_pago_db = $metodo_pago;
            }
        } else {
            DB::table('ordenes')->where('id', $orden_id)->update(['ticket_generado' => 1]);
        }

        // Obtener detalles de la orden con el mesero
        $orden = DB::table('ordenes as o')
            ->leftJoin('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('o.*', 'u.usuario as nombre_mesero')
            ->where('o.id', $orden_id)
            ->first();

        $fecha_formateada = Carbon::parse($orden->fecha)->format('d/m/Y H:i');

        // Obtener los items de la orden
        $items_raw = DB::table('orden_items as oi')
            ->join('productos as p', 'oi.producto_id', '=', 'p.id')
            ->select('oi.*', 'p.nombre', 'p.precio')
            ->where('oi.orden_id', $orden_id)
            ->orderBy('p.nombre')
            ->get();

        $total = 0;
        $items = [];
        foreach ($items_raw as $item) {
            $es_cancelado = in_array($item->estado, ['cancelado', 'cancelada']);
            $precio_ticket = $es_cancelado ? 0.00 : $item->precio;
            $subtotal_ticket = $es_cancelado ? 0.00 : ($item->precio * $item->cantidad);
            
            if (!$es_cancelado) {
                $items[] = [
                    'nombre' => $item->nombre,
                    'cantidad' => $item->cantidad,
                    'precio' => $precio_ticket,
                    'subtotal' => $subtotal_ticket
                ];
                $total += $subtotal_ticket;
            }
        }

        // Configuración
        $config = DB::table('configuraciones')->pluck('valor', 'clave')->toArray();
        $nombre_restaurante = $config['nombre_restaurante'] ?? "¡TomaPedidos! Restaurant";
        $direccion_restaurante = $config['direccion_restaurante'] ?? "Calle Principal #123, Ciudad";
        $telefono_restaurante = $config['telefono_restaurante'] ?? "Tel: (123) 456-7890";
        $rfc_restaurante = $config['rfc_restaurante'] ?? "RFC: XXXX000000XXX";

        $numero_ticket = date('Ymd') . '-' . $orden_id;
        $subtotal = $total / 1.16;
        $iva = $total - $subtotal;
        $metodo_pago_a_mostrar = $metodo_pago_db ? ucfirst($metodo_pago_db) : 'No especificado';

        $url_factura = ($config['url_base'] ?? "http://localhost:8000") . "/facturar?id=" . $orden_id;
        $qr_url = "https://api.qrserver.com/v1/create-qr-code/?size=150x150&data=" . urlencode($url_factura);

        $html = "
<!DOCTYPE html>
<html lang='es'>
<head>
    <meta charset='UTF-8'>
    <meta name='viewport' content='width=device-width, initial-scale=1.0'>
    <title>Ticket de Pago #$orden_id</title>
    <style>
        @media print { .no-print { display: none; } }
        body { font-family: 'Courier New', monospace; margin: 0; padding: 10px; width: 80mm; max-width: 80mm; margin: 0 auto; font-size: 12px; line-height: 1.4; }
        .ticket { width: 100%; background-color: white; }
        .header { text-align: center; margin-bottom: 10px; }
        .header-title { font-size: 16px; font-weight: bold; margin-bottom: 5px; }
        .header-details { font-size: 12px; margin-bottom: 3px; }
        .divider { border-bottom: 1px dashed #000; margin: 10px 0; }
        .ticket-info { margin-bottom: 10px; }
        .ticket-info div { margin-bottom: 3px; }
        .items { width: 100%; border-collapse: collapse; }
        .items th { text-align: left; border-bottom: 1px solid #000; padding: 3px 0; }
        .items td { padding: 3px 0; vertical-align: top; }
        .totals { margin-top: 10px; text-align: right; }
        .total-line { display: flex; justify-content: space-between; margin-bottom: 3px; }
        .bold { font-weight: bold; }
        .footer { text-align: center; margin-top: 15px; font-size: 10px; }
        .actions { margin-top: 20px; display: flex; justify-content: center; gap: 10px; }
        button { padding: 8px 15px; border: none; border-radius: 5px; cursor: pointer; font-weight: bold; }
        .print-btn { background-color: #007bff; color: white; }
        .close-btn { background-color: #6c757d; color: white; }
    </style>
</head>
<body onload='window.print()'>
    <div class='ticket'>
        <div class='header'>
            <div class='header-title'>$nombre_restaurante</div>
            <div class='header-details'>$direccion_restaurante</div>
            <div class='header-details'>$telefono_restaurante</div>
            <div class='header-details'>$rfc_restaurante</div>
        </div>
        
        <div class='divider'></div>
        
        <div class='ticket-info'>
            <div><strong>TICKET:</strong> #$numero_ticket</div>
            <div><strong>MESA:</strong> {$orden->mesa}</div>
            <div><strong>FECHA:</strong> $fecha_formateada</div>
            <div><strong>MESERO:</strong> " . htmlspecialchars($orden->nombre_mesero ?? 'N/A') . "</div>
            <div><strong>MÉTODO DE PAGO:</strong> " . htmlspecialchars($metodo_pago_a_mostrar) . "</div>
        </div>
        
        <div class='divider'></div>
        
        <table class='items'>
            <thead>
                <tr>
                    <th style='width: 60%;'>Descripción</th>
                    <th style='width: 10%;'>Cant.</th>
                    <th style='width: 30%; text-align: right;'>Importe</th>
                </tr>
            </thead>
            <tbody>";

        foreach ($items as $item) {
            $html .= "
                <tr>
                    <td>" . htmlspecialchars($item['nombre']) . "</td>
                    <td>{$item['cantidad']}</td>
                    <td style='text-align: right;'>$" . number_format($item['subtotal'], 2) . "</td>
                </tr>";
        }

        $html .= "
            </tbody>
        </table>
        
        <div class='divider'></div>
        
        <div class='totals'>
            <div class='total-line'>
                <span>Subtotal:</span>
                <span>$" . number_format($subtotal, 2) . "</span>
            </div>
            <div class='total-line'>
                <span>IVA (16%):</span>
                <span>$" . number_format($iva, 2) . "</span>
            </div>
            <div class='total-line bold'>
                <span>TOTAL:</span>
                <span>$" . number_format($total, 2) . "</span>
            </div>
        </div>
        
        <div class='divider'></div>
        
        <div class='footer'>
            <p>¡GRACIAS POR SU PREFERENCIA!</p>
            <p>Este documento no es un comprobante fiscal.</p>
            <div style='text-align:center; margin: 15px 0;'>
                <img src='$qr_url' alt='QR Factura' width='150' height='150'/>
                <div style='font-size:10px; color:#999;'>Escanea para facturar</div>
            </div>
        </div>
    </div>
    
    <div class='actions no-print'>
        <button onclick='window.print();' class='print-btn'>Imprimir Ticket</button>
        <button onclick='window.close();' class='close-btn'>Cerrar</button>
    </div>
</body>
</html>";

        return response($html);
    }

    private function cargarVentas($desde, $hasta, &$response)
    {
        $ventas_data = [];
        $total_ventas = 0;
        $total_ordenes = 0;

        $res = DB::table('ordenes')
            ->selectRaw('DATE(fecha) as fecha, COUNT(*) as num_ordenes, SUM(total) as total')
            ->whereDate('fecha', '>=', $desde)
            ->whereDate('fecha', '<=', $hasta)
            ->whereIn('estado', ['entregado', 'completada'])
            ->groupBy(DB::raw('DATE(fecha)'))
            ->orderBy('fecha', 'asc')
            ->get();

        foreach ($res as $row) {
            $ventas_data[] = [
                'fecha' => $row->fecha,
                'num_ordenes' => (int)$row->num_ordenes,
                'total' => (float)$row->total,
            ];
            $total_ventas += (float)$row->total;
            $total_ordenes += (int)$row->num_ordenes;
        }

        $response['ventas_por_dia'] = $ventas_data;
        $response['total_ventas'] = $total_ventas;
        $response['total_ordenes'] = $total_ordenes;
    }

    private function cargarProductos($desde, $hasta, &$response)
    {
        $res = DB::table('ordenes as o')
            ->join('orden_items as oi', 'o.id', '=', 'oi.orden_id')
            ->join('productos as p', 'oi.producto_id', '=', 'p.id')
            ->selectRaw('p.id, p.nombre, SUM(oi.cantidad) as cantidad, p.precio, SUM(oi.cantidad * p.precio) as total')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->whereIn('o.estado', ['entregado', 'completada'])
            ->whereNotIn('oi.estado', ['cancelado', 'cancelada'])
            ->groupBy('p.id', 'p.nombre', 'p.precio')
            ->orderBy('cantidad', 'desc')
            ->limit(20)
            ->get();

        $productos_data = [];
        foreach ($res as $row) {
            $productos_data[] = [
                'id' => (int)$row->id,
                'nombre' => $row->nombre,
                'cantidad' => (int)$row->cantidad,
                'precio' => (float)$row->precio,
                'total' => (float)$row->total,
            ];
        }

        $response['productos_top'] = $productos_data;
    }

    private function cargarMeseros($desde, $hasta, &$response)
    {
        $res = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->selectRaw('u.id as mesero_id, u.usuario as mesero, COUNT(o.id) as num_ordenes, SUM(o.total) as total')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->whereIn('o.estado', ['entregado', 'completada'])
            ->groupBy('u.id', 'u.usuario')
            ->orderBy('total', 'desc')
            ->get();

        $meseros_data = [];
        foreach ($res as $row) {
            $meseros_data[] = [
                'mesero_id' => (int)$row->mesero_id,
                'mesero' => $row->mesero,
                'num_ordenes' => (int)$row->num_ordenes,
                'total' => (float)$row->total,
            ];
        }

        $response['ventas_por_mesero'] = $meseros_data;
    }

    private function cargarMesas($desde, $hasta, &$response)
    {
        $res = DB::table('ordenes as o')
            ->selectRaw('o.mesa, COUNT(o.id) as num_ordenes, ROUND(AVG(TIMESTAMPDIFF(MINUTE, o.fecha, o.fecha_completado)), 0) as tiempo_promedio, SUM(o.total) as total')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->whereIn('o.estado', ['entregado', 'completada'])
            ->groupBy('o.mesa')
            ->orderBy('num_ordenes', 'desc')
            ->get();

        $mesas_data = [];
        foreach ($res as $row) {
            $mesas_data[] = [
                'mesa' => $row->mesa,
                'num_ordenes' => (int)$row->num_ordenes,
                'tiempo_promedio' => (int)($row->tiempo_promedio ?? 0),
                'total' => (float)$row->total,
            ];
        }
        $response['mesas_utilizacion'] = $mesas_data;
    }

    private function cargarMermas($desde, $hasta, &$response)
    {
        $res = DB::table('mermas as m')
            ->leftJoin('productos as p', 'm.producto_id', '=', 'p.id')
            ->leftJoin('inventario as i', 'm.inventario_id', '=', 'i.id')
            ->select(
                'm.id',
                'm.cantidad',
                'm.motivo',
                'm.costo_perdido',
                'm.fecha_registro',
                DB::raw("COALESCE(p.nombre, i.nombre, 'Desconocido') as item_nombre")
            )
            ->whereDate('m.fecha_registro', '>=', $desde)
            ->whereDate('m.fecha_registro', '<=', $hasta)
            ->get();

        $mermas_data = [];
        $total_perdido = 0;
        foreach ($res as $row) {
            $mermas_data[] = [
                'id' => $row->id,
                'item_nombre' => $row->item_nombre,
                'cantidad' => (float)$row->cantidad,
                'motivo' => $row->motivo,
                'costo_perdido' => (float)$row->costo_perdido,
                'fecha' => $row->fecha_registro
            ];
            $total_perdido += (float)$row->costo_perdido;
        }

        $response['mermas_data'] = $mermas_data;
        $response['total_perdido_mermas'] = $total_perdido;
    }

    private function cargarCOGS($desde, $hasta, &$response)
    {
        // Inventario Final: Suma del valor actual del inventario
        $inventario_final = DB::table('inventario')
            ->selectRaw('SUM(cantidad * precio_unitario) as total')
            ->value('total') ?? 0;

        // Compras: Entradas de inventario en el período
        $compras = DB::table('movimientos_inventario as mi')
            ->join('inventario as i', 'mi.inventario_id', '=', 'i.id')
            ->where('mi.tipo_movimiento', 'entrada')
            ->whereDate('mi.fecha', '>=', $desde)
            ->whereDate('mi.fecha', '<=', $hasta)
            ->selectRaw('SUM(mi.cantidad * i.precio_unitario) as total')
            ->value('total') ?? 0;

        // Costo de Ventas (COGS) real basado en salidas (ventas y uso) en el período
        $salidas = DB::table('movimientos_inventario as mi')
            ->join('inventario as i', 'mi.inventario_id', '=', 'i.id')
            ->where('mi.tipo_movimiento', 'salida') // salidas regulares (ventas)
            ->whereDate('mi.fecha', '>=', $desde)
            ->whereDate('mi.fecha', '<=', $hasta)
            ->selectRaw('SUM(mi.cantidad * i.precio_unitario) as total')
            ->value('total') ?? 0;
            
        // Inventario Inicial = Fin - Compras + Costos Salidas + Ajustes (lo simplificamos a Fin - Compras + COGS)
        $inventario_inicial = $inventario_final - $compras + $salidas;

        $response['cogs'] = [
            'inventario_inicial' => (float)$inventario_inicial,
            'compras' => (float)$compras,
            'inventario_final' => (float)$inventario_final,
            'costo_ventas' => (float)$salidas
        ];
    }

    private function cargarStockCritico(&$response)
    {
        $res = DB::table('inventario')
            ->select('id', 'nombre', 'cantidad', 'stock_minimo', 'unidad_medida')
            ->whereRaw('cantidad <= stock_minimo')
            ->get();

        $stock_critico = [];
        foreach ($res as $row) {
            $stock_critico[] = [
                'id' => $row->id,
                'nombre' => $row->nombre,
                'cantidad' => (float)$row->cantidad,
                'stock_minimo' => (float)$row->stock_minimo,
                'unidad_medida' => $row->unidad_medida,
                'diferencia' => (float)$row->cantidad - (float)$row->stock_minimo
            ];
        }

        $response['stock_critico'] = $stock_critico;
    }

    private function cargarCancelaciones($desde, $hasta, &$response)
    {
        // Cancelaciones (si recordamos la tabla cancelaciones_items de la db)
        if (Schema::hasTable('cancelaciones_items')) {
            $res = DB::table('cancelaciones_items as ci')
                ->join('productos as p', 'ci.producto_id', '=', 'p.id')
                ->join('usuarios as u', 'ci.mesero_id', '=', 'u.id') // o autorizador
                ->select('ci.*', 'p.nombre as producto', 'u.usuario as autorizador', 'p.precio')
                ->whereDate('ci.fecha', '>=', $desde)
                ->whereDate('ci.fecha', '<=', $hasta)
                ->get();

            $cancelaciones = [];
            foreach ($res as $row) {
                $cancelaciones[] = [
                    'id' => $row->id,
                    'producto' => $row->producto,
                    'cantidad' => $row->cantidad,
                    'motivo' => $row->motivo,
                    'autorizador' => $row->autorizador,
                    'fecha' => $row->fecha,
                    'costo' => $row->cantidad * $row->precio
                ];
            }
            $response['cancelaciones'] = $cancelaciones;
        } else {
            $response['cancelaciones'] = [];
        }

        // Cortesías
        $cortesias = DB::table('orden_items as oi')
            ->join('ordenes as o', 'oi.orden_id', '=', 'o.id')
            ->join('productos as p', 'oi.producto_id', '=', 'p.id')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('oi.id', 'p.nombre as producto', 'oi.cantidad', 'oi.notas', 'u.usuario as mesero', 'o.fecha')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->where(function($q) {
                $q->where('oi.precio_unitario', 0)
                  ->orWhere('oi.notas', 'LIKE', '%cortesia%')
                  ->orWhere('oi.notas', 'LIKE', '%cortesía%');
            })
            ->get();
        
        // Agrupar cortesías por mesero para el gráfico
        $cortesias_agrupadas = DB::table('orden_items as oi')
            ->join('ordenes as o', 'oi.orden_id', '=', 'o.id')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->selectRaw('u.usuario as mesero, COUNT(oi.id) as cantidad, SUM(oi.cantidad * COALESCE(oi.precio_unitario, 0)) as total')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->where(function($q) {
                $q->where('oi.precio_unitario', 0)
                  ->orWhere('oi.notas', 'LIKE', '%cortesia%')
                  ->orWhere('oi.notas', 'LIKE', '%cortesía%');
            })
            ->groupBy('u.id', 'u.usuario')
            ->orderBy('cantidad', 'desc')
            ->get();
        
        $response['cortesias'] = $cortesias_agrupadas->map(function($r) {
            return [
                'mesero' => $r->mesero,
                'cantidad' => (int)$r->cantidad,
                'total' => (float)$r->total,
            ];
        })->values()->toArray();
    }

    private function cargarArqueosCaja($desde, $hasta, &$response)
    {
        $res = DB::table('cortes_caja as cc')
            ->join('usuarios as u', 'cc.usuario_id', '=', 'u.id')
            ->select('cc.*', 'u.usuario as cajero')
            ->whereDate('cc.fecha', '>=', $desde)
            ->whereDate('cc.fecha', '<=', $hasta)
            ->orderBy('cc.fecha', 'desc')
            ->get();

        $arqueos = [];
        foreach ($res as $row) {
            $arqueos[] = [
                'id' => $row->id,
                'cajero' => $row->cajero,
                'fecha' => $row->fecha,
                'venta_esperada' => (float)$row->monto_total,
                'venta_real' => isset($row->monto_real) ? (float)$row->monto_real : (float)$row->monto_total,
                'diferencia' => isset($row->monto_real) ? ((float)$row->monto_real - (float)$row->monto_total) : 0,
                'tipo' => $row->tipo
            ];
        }

        $response['arqueos_caja'] = $arqueos;
    }

    private function cargarMatrizBC($desde, $hasta, &$response)
    {
        // Query para obtener ventas y costos de cada producto
        $res = DB::table('orden_items as oi')
            ->join('ordenes as o', 'oi.orden_id', '=', 'o.id')
            ->join('productos as p', 'oi.producto_id', '=', 'p.id')
            ->selectRaw('p.id, p.nombre, p.precio, SUM(oi.cantidad) as cantidad_vendida')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->whereIn('o.estado', ['entregada', 'completada'])
            ->groupBy('p.id', 'p.nombre', 'p.precio')
            ->get();

        // Calcular el costo de la receta para cada producto
        $productos = [];
        $total_vendidos = 0;
        $total_margen_global = 0;
        $count_productos = count($res);

        foreach ($res as $row) {
            $costo_receta = DB::table('receta_items as ri')
                ->join('inventario as i', 'ri.inventario_id', '=', 'i.id')
                ->where('ri.producto_id', $row->id)
                ->sum(DB::raw('ri.cantidad_necesaria * i.precio_unitario')) ?? 0;

            // Si no hay receta, asumimos un margen del 60% standard
            if ($costo_receta == 0) {
                $costo_receta = $row->precio * 0.40;
            }

            $margen_unitario = $row->precio - $costo_receta;
            $margen_total = $margen_unitario * $row->cantidad_vendida;

            $productos[] = [
                'id' => $row->id,
                'nombre' => $row->nombre,
                'cantidad' => $row->cantidad_vendida,
                'margen_unitario' => $margen_unitario,
                'rentabilidad_total' => $margen_total,
                'costo' => $costo_receta,
            ];

            $total_vendidos += $row->cantidad_vendida;
            $total_margen_global += $margen_total;
        }

        if ($count_productos > 0) {
            $promedio_ventas = $total_vendidos / $count_productos;
            $promedio_margen = $total_margen_global / $count_productos;
        } else {
            $promedio_ventas = 0;
            $promedio_margen = 0;
        }

        $matriz = [];
        foreach ($productos as &$p) {
            if ($p['cantidad'] >= $promedio_ventas && $p['rentabilidad_total'] >= $promedio_margen) {
                $p['categoria_bc'] = 'Estrella'; // Popular y Rentable
            } elseif ($p['cantidad'] >= $promedio_ventas && $p['rentabilidad_total'] < $promedio_margen) {
                $p['categoria_bc'] = 'Caballo'; // Popular / Bajo margen
            } elseif ($p['cantidad'] < $promedio_ventas && $p['rentabilidad_total'] >= $promedio_margen) {
                $p['categoria_bc'] = 'Puzzle'; // Poco popular / Rentable
            } else {
                $p['categoria_bc'] = 'Perro'; // Bajo ambos
            }
            $matriz[] = $p;
        }

        // Ordenar por categoria y luego por ventas
        usort($matriz, function($a, $b) {
            return strcmp($a['categoria_bc'], $b['categoria_bc']) ?: $b['cantidad'] <=> $a['cantidad'];
        });

        $response['matriz_bc'] = $matriz;
        $response['bc_promedios'] = [
            'ventas' => $promedio_ventas,
            'margen' => $promedio_margen
        ];
    }

    private function cargarTicketPromedio($desde, $hasta, &$response)
    {
        // Ticket Promedio = (Venta Total / Número de Ordenes)
        $res = DB::table('ordenes')
            ->whereDate('fecha', '>=', $desde)
            ->whereDate('fecha', '<=', $hasta)
            ->whereIn('estado', ['entregado', 'completada'])
            ->selectRaw('SUM(total) as venta_total, COUNT(id) as total_ordenes')
            ->first();

        $venta_total = (float)$res->venta_total;
        $total_ordenes = (int)$res->total_ordenes;
        $ticket_promedio = $total_ordenes > 0 ? $venta_total / $total_ordenes : 0;

        $response['ticket_promedio_data'] = [
            'venta_total' => $venta_total,
            'total_ordenes' => $total_ordenes,
            'ticket_promedio' => $ticket_promedio
        ];
    }

    private function cargarMapaCalor($desde, $hasta, &$response)
    {
        $res = DB::table('ordenes')
            ->whereDate('fecha', '>=', $desde)
            ->whereDate('fecha', '<=', $hasta)
            ->selectRaw('HOUR(fecha) as hora, COUNT(*) as cantidad_ordenes, SUM(total) as total_ventas')
            ->groupBy('hora')
            ->orderBy('hora', 'asc')
            ->get();

        $mapa = [];
        foreach ($res as $row) {
            $mapa[] = [
                'hora' => sprintf('%02d:00', $row->hora),
                'ordenes' => (int)$row->cantidad_ordenes,
                'ventas' => (float)$row->total_ventas
            ];
        }

        $response['mapa_calor'] = $mapa;
    }

    private function cargarConsumoInterno($desde, $hasta, &$response)
    {
        // Se asume Consumo Interno para órdenes cuya mesa diga 'personal' o 'staff' o tengan notas al respecto
        // En nuestro caso usaremos la tabla `ordenes` donde la `mesa` concuerde con consumo interno.
        $res = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('o.id', 'o.fecha', 'o.mesa', 'o.comentarios', 'o.total', 'u.usuario')
            ->whereDate('o.fecha', '>=', $desde)
            ->whereDate('o.fecha', '<=', $hasta)
            ->where(function($q) {
                $q->where('o.mesa', 'LIKE', '%personal%')
                  ->orWhere('o.mesa', 'LIKE', '%staff%')
                  ->orWhere('o.comentarios', 'LIKE', '%consumo interno%');
            })
            ->get();

        $consumo = [];
        $total_consumo = 0;
        foreach ($res as $row) {
            $consumo[] = [
                'orden_id' => $row->id,
                'fecha' => $row->fecha,
                'usuario' => $row->usuario,      // alias para el getter consumoPorUsuario
                'asignado_a' => $row->usuario,
                'notas' => $row->comentarios,
                'total' => (float)$row->total
            ];
            $total_consumo += (float)$row->total;
        }

        $response['consumo_interno'] = [
            'detalle' => $consumo,
            'total_consumo' => $total_consumo
        ];
    }
}
