<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use App\Models\Usuario;

class RendimientoController extends Controller
{
    /**
     * Obtiene estadísticas de rendimiento de los empleados
     */
    public function getEstadisticas(Request $request)
    {
        $fechaInicio = $request->get('fecha_inicio', date('Y-m-01')); // Por defecto, inicio de mes
        $fechaFin = $request->get('fecha_fin', date('Y-m-d'));

        // 1. Ventas por mesero (Meseros - categoria_id = 2)
        $ventasPorMesero = DB::table('ordenes')
            ->join('usuarios', 'ordenes.mesero_id', '=', 'usuarios.id')
            ->whereBetween('ordenes.fecha', [$fechaInicio, $fechaFin])
            ->where('ordenes.estado', '!=', 'cancelada')
            ->select('usuarios.id', 'usuarios.nombre', DB::raw('COUNT(ordenes.id) as total_ordenes'), DB::raw('SUM(ordenes.total) as total_ventas'))
            ->groupBy('usuarios.id', 'usuarios.nombre')
            ->orderByDesc('total_ventas')
            ->get();

        // 2. Tiempos promedio de cocina
        $tiempoCocina = DB::table('ordenes')
            ->whereBetween('fecha', [$fechaInicio, $fechaFin])
            ->where('estado', 'completada')
            ->whereNotNull('fecha_completado')
            ->select(DB::raw('AVG(TIMESTAMPDIFF(MINUTE, fecha, fecha_completado)) as tiempo_promedio_minutos'))
            ->first();

        // 3. Mesas Atendidas por Cajero (categoria_id = 1) - Basado en cortes de caja
        $ordenesPorCajero = DB::table('cortes_caja')
            ->join('usuarios', 'cortes_caja.usuario_id', '=', 'usuarios.id')
            ->whereBetween(DB::raw('DATE(cortes_caja.fecha)'), [$fechaInicio, $fechaFin])
            ->select('usuarios.id', 'usuarios.nombre', DB::raw('COUNT(cortes_caja.id) as cortes_realizados'), DB::raw('SUM(cortes_caja.monto_total) as dinero_procesado'))
            ->groupBy('usuarios.id', 'usuarios.nombre')
            ->get();


        return response()->json([
            'error' => false,
            'data' => [
                'periodo' => [
                    'inicio' => $fechaInicio,
                    'fin' => $fechaFin
                ],
                'ventas_meseros' => $ventasPorMesero,
                'tiempo_cocina_promedio' => round($tiempoCocina->tiempo_promedio_minutos ?? 0, 2),
                'actividad_cajeros' => $ordenesPorCajero
            ]
        ]);
    }
}
