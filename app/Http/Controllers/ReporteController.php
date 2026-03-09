<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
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
                case 'ventas':
                    $this->cargarVentas($fecha_desde, $fecha_hasta, $response);
                    break;
                case 'productos':
                    $this->cargarProductos($fecha_desde, $fecha_hasta, $response);
                    break;
                case 'meseros':
                    $this->cargarMeseros($fecha_desde, $fecha_hasta, $response);
                    break;
                case 'mesas':
                    $this->cargarMesas($fecha_desde, $fecha_hasta, $response);
                    break;
                case 'todos':
                    $this->cargarVentas($fecha_desde, $fecha_hasta, $response);
                    $this->cargarProductos($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMeseros($fecha_desde, $fecha_hasta, $response);
                    $this->cargarMesas($fecha_desde, $fecha_hasta, $response);
                    break;
                default:
                    return response()->json(['success' => false, 'message' => 'Tipo de reporte no válido']);
            }

            return response()->json($response);

        } catch (\Exception $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()]);
        }
    }

    // GET /api/reporte_directo.php
    public function exportarPDF(Request $request)
    {
        $fecha_desde = $request->input('desde', Carbon::today()->subDays(7)->toDateString());
        $fecha_hasta = $request->input('hasta', Carbon::today()->toDateString());
        $tipo_reporte = $request->input('tipo', 'ventas');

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
}
