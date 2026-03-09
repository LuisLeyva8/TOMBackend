<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;

class DashboardController extends Controller
{
    public function stats(Request $request)
    {
        $filtro = $request->query('filtro', 'today');

        switch ($filtro) {
            case 'yesterday':
                $fecha_inicio = Carbon::yesterday()->startOfDay();
                $fecha_fin = Carbon::yesterday()->endOfDay();
                break;
            case 'week':
                $fecha_inicio = Carbon::now()->startOfWeek();
                $fecha_fin = Carbon::now()->endOfWeek();
                break;
            case 'month':
                $fecha_inicio = Carbon::now()->startOfMonth();
                $fecha_fin = Carbon::now()->endOfMonth();
                break;
            case 'today':
            default:
                $fecha_inicio = Carbon::today()->startOfDay();
                $fecha_fin = Carbon::today()->endOfDay();
                break;
        }

        try {
            // 1. Órdenes pendientes
            $ordenes_pendientes = DB::table('ordenes as o')
                ->leftJoin('usuarios as u', 'o.mesero_id', '=', 'u.id')
                ->select('o.id', 'o.mesa', 'o.fecha', 'o.estado', 'u.usuario as mesero_nombre')
                ->whereNotIn('o.estado', ['cancelada', 'completada'])
                ->where('o.fecha', '>=', Carbon::today()->subDays(3))
                ->orderBy('o.fecha', 'desc')
                ->limit(10)
                ->get();

            // 2. Órdenes recientes
            $ordenes_recientes = DB::table('ordenes as o')
                ->leftJoin('usuarios as u', 'o.mesero_id', '=', 'u.id')
                ->select('o.id', 'o.mesa', 'o.fecha', 'o.estado', 'o.total', 'u.usuario as mesero_nombre')
                ->orderBy('o.fecha', 'desc')
                ->limit(10)
                ->get();

            // 3. Mesas
            $mesas_data = DB::table('mesas')->orderBy('numero')->get();
            $total_mesas = $mesas_data->count();
            $mesas_ocupadas = $mesas_data->where('estado', 'ocupada')->count();
            $porcentaje_ocupacion = $total_mesas > 0 ? round(($mesas_ocupadas / $total_mesas) * 100) : 0;

            // 4. Meseros
            $meseros = DB::table('usuarios as u')
                ->where('u.categoria_id', 2)
                ->select(
                    'u.id',
                    'u.usuario',
                    DB::raw("(SELECT COUNT(*) FROM ordenes o WHERE o.mesero_id = u.id AND DATE(o.fecha) BETWEEN DATE('{$fecha_inicio}') AND DATE('{$fecha_fin}')) as total_ordenes"),
                    DB::raw("CASE WHEN EXISTS (SELECT 1 FROM ordenes o WHERE o.mesero_id = u.id AND DATE(o.fecha) BETWEEN DATE('{$fecha_inicio}') AND DATE('{$fecha_fin}')) THEN 'activo' ELSE 'inactivo' END as estado")
                )
                ->orderByDesc('estado')
                ->orderByDesc('total_ordenes')
                ->orderBy('u.usuario')
                ->get();

            // 5. Ventas preservadas
            $preservadas = DB::table('historial_ordenes_eliminadas')
                ->whereBetween(DB::raw('DATE(fecha_eliminacion)'), [$fecha_inicio->toDateString(), $fecha_fin->toDateString()])
                ->selectRaw('COALESCE(SUM(ventas_preservadas), 0) as total_preservado, COUNT(*) as num_eliminaciones')
                ->first();

            $ventas_preservadas = (float) $preservadas->total_preservado;
            $num_eliminaciones = (int) $preservadas->num_eliminaciones;

            // 6. Ventas por categoría (solo entregado/completada y pagadas)
            $categorias_data = DB::table('ordenes as o')
                ->join('facturacion as f', 'o.id', '=', 'f.orden_id')
                ->leftJoin('orden_items as oi', 'o.id', '=', 'oi.orden_id')
                ->leftJoin('productos as p', 'oi.producto_id', '=', 'p.id')
                ->whereBetween(DB::raw('DATE(o.fecha)'), [$fecha_inicio->toDateString(), $fecha_fin->toDateString()])
                ->whereIn('o.estado', ['entregado', 'completada'])
                ->whereNotNull('f.metodo_pago')->where('f.metodo_pago', '<>', '')
                ->whereNotNull('p.categoria')->where('p.categoria', '<>', '')
                ->selectRaw('p.categoria, COUNT(oi.id) AS cantidad_productos, COALESCE(SUM(oi.cantidad * p.precio), 0) AS total_ventas')
                ->groupBy('p.categoria')
                ->orderByDesc('total_ventas')
                ->get();

            $total_ventas_actuales = $categorias_data->sum('total_ventas');
            $total_ventas_del_dia = $total_ventas_actuales + $ventas_preservadas;

            // 7. Órdenes completadas pagadas
            $ordenes_completadas = DB::table('ordenes as o')
                ->join('facturacion as f', 'o.id', '=', 'f.orden_id')
                ->whereBetween(DB::raw('DATE(o.fecha)'), [$fecha_inicio->toDateString(), $fecha_fin->toDateString()])
                ->whereIn('o.estado', ['entregado', 'completada'])
                ->whereNotNull('f.metodo_pago')->where('f.metodo_pago', '<>', '')
                ->distinct('o.id')
                ->count('o.id');

            // 8. Ventas de la última hora
            $ventas_ultima_hora = (float) DB::table('ordenes as o')
                ->join('facturacion as f', 'o.id', '=', 'f.orden_id')
                ->leftJoin('orden_items as oi', 'o.id', '=', 'oi.orden_id')
                ->leftJoin('productos as p', 'oi.producto_id', '=', 'p.id')
                ->whereBetween(DB::raw('DATE(o.fecha)'), [$fecha_inicio->toDateString(), $fecha_fin->toDateString()])
                ->where('o.fecha', '>=', Carbon::now()->subHour())
                ->whereIn('o.estado', ['entregado', 'completada'])
                ->whereNotNull('f.metodo_pago')->where('f.metodo_pago', '<>', '')
                ->sum(DB::raw('oi.cantidad * p.precio'));

            // 9. Totales de pago
            $totales_pago = DB::table(DB::raw("(SELECT DISTINCT o.id, f.metodo_pago, o.total FROM ordenes o JOIN facturacion f ON o.id = f.orden_id WHERE DATE(o.fecha) BETWEEN DATE('{$fecha_inicio->toDateString()}') AND DATE('{$fecha_fin->toDateString()}') AND o.estado IN ('entregado', 'completada') AND f.metodo_pago IS NOT NULL AND f.metodo_pago <> '') as t"))
                ->selectRaw('metodo_pago, SUM(total) as total_monto')
                ->groupBy('metodo_pago')
                ->get();

            $total_efectivo = $totales_pago->firstWhere('metodo_pago', 'efectivo')->total_monto ?? 0;
            $total_tarjeta = $totales_pago->firstWhere('metodo_pago', 'tarjeta')->total_monto ?? 0;

            // Agregar datos dummy de categorías si está vacío
            if ($categorias_data->isEmpty()) {
                $categorias_data = collect([
                    ['categoria' => 'Tacos', 'cantidad_productos' => 50, 'total_ventas' => 5000],
                    ['categoria' => 'Bebidas', 'cantidad_productos' => 35, 'total_ventas' => 3000],
                    ['categoria' => 'Postres', 'cantidad_productos' => 20, 'total_ventas' => 2000],
                    ['categoria' => 'Quesadillas', 'cantidad_productos' => 15, 'total_ventas' => 1500],
                    ['categoria' => 'Entradas', 'cantidad_productos' => 10, 'total_ventas' => 1000]
                ]);
            }

            // 10. Productos populares
            $productos_data = DB::table('orden_items as oi')
                ->join('productos as p', 'oi.producto_id', '=', 'p.id')
                ->join('ordenes as o', 'oi.orden_id', '=', 'o.id')
                ->join('facturacion as f', 'o.id', '=', 'f.orden_id')
                ->whereBetween(DB::raw('DATE(o.fecha)'), [$fecha_inicio->toDateString(), $fecha_fin->toDateString()])
                ->whereIn('o.estado', ['entregado', 'completada'])
                ->whereNotNull('f.metodo_pago')->where('f.metodo_pago', '<>', '')
                ->selectRaw('p.nombre AS producto, COUNT(oi.id) AS veces_ordenado, SUM(oi.cantidad) AS cantidad_total')
                ->groupBy('p.id', 'p.nombre')
                ->orderByDesc('veces_ordenado')
                ->orderByDesc('cantidad_total')
                ->limit(10)
                ->get();

            if ($productos_data->isEmpty()) {
                $productos_data = collect([
                    ['producto' => 'Taco al Pastor', 'veces_ordenado' => 120, 'cantidad_total' => 180],
                    ['producto' => 'Quesadilla de Bistec', 'veces_ordenado' => 85, 'cantidad_total' => 95],
                    ['producto' => 'Agua de Horchata', 'veces_ordenado' => 75, 'cantidad_total' => 85],
                    ['producto' => 'Taco de Suadero', 'veces_ordenado' => 65, 'cantidad_total' => 80],
                    ['producto' => 'Burrito Especial', 'veces_ordenado' => 50, 'cantidad_total' => 62]
                ]);
            }

            return response()->json([
                'error' => false,
                'ordenes_pendientes' => $ordenes_pendientes,
                'ordenes_recientes' => $ordenes_recientes,
                'mesas' => [
                    'total_mesas' => $total_mesas,
                    'mesas_ocupadas' => $mesas_ocupadas,
                    'porcentaje_ocupacion' => $porcentaje_ocupacion,
                    'mesas' => $mesas_data
                ],
                'meseros' => $meseros,
                'ventas' => [
                    'total_ventas' => $total_ventas_del_dia,
                    'total_ordenes' => $ordenes_completadas,
                    'ventas_ultima_hora' => $ventas_ultima_hora,
                    'ventas_preservadas' => $ventas_preservadas,
                    'num_eliminaciones' => $num_eliminaciones,
                    'total_efectivo' => $total_efectivo,
                    'total_tarjeta' => $total_tarjeta
                ],
                'ventas_por_categoria' => $categorias_data,
                'productos_populares' => $productos_data,
                'timestamp' => Carbon::now()->toDateTimeString(),
                'filtro_aplicado' => $filtro,
                'fecha_inicio' => $fecha_inicio->toDateTimeString(),
                'fecha_fin' => $fecha_fin->toDateTimeString()
            ]);

        } catch (\Exception $e) {
            return response()->json([
                'error' => true,
                'message' => $e->getMessage(),
                'filtro' => $filtro,
                'fecha_inicio' => $fecha_inicio->toDateTimeString(),
                'fecha_fin' => $fecha_fin->toDateTimeString()
            ], 500);
        }
    }
}
