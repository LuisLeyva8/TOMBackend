<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * CocinaController
 *
 * Migración de: /api/cocina.php
 *
 * Angular llama:
 *   GET  /api/cocina.php?action=get_data            → datos de cocina
 *   POST /api/cocina.php?action=actualizar_estado   → cambiar estado orden
 *   POST /api/cocina.php?action=rechazar_item       → rechazar item
 *
 * Respuesta GET (CocinaData interface Angular):
 * {
 *   "error": false,
 *   "contadores": { "pendientes": N, "preparando": N, "completadas": N },
 *   "ordenes_pendientes": [...],
 *   "ordenes_preparando": [...]
 * }
 */
class CocinaController extends Controller
{
    /**
     * GET /api/cocina
     * Angular: GET /api/cocina.php?action=get_data
     */
    public function getData(Request $request)
    {
        try {
            $ordenesQuery = DB::table('ordenes as o')
                ->join('mesas as m', 'o.mesa_id', '=', 'm.id')
                ->join('usuarios as u', 'o.usuario_id', '=', 'u.id')
                ->whereIn('o.estado', ['pendiente', 'preparando'])
                ->select(
                'o.id',
                'm.numero as mesa',
                'o.fecha',
                DB::raw("DATE_FORMAT(o.fecha,'%H:%i') as hora_formateada"),
                'u.nombre as mesero',
                'o.estado',
                DB::raw('TIMESTAMPDIFF(MINUTE, o.fecha, NOW()) as minutos_pasados'),
                'o.comentarios'
            )
                ->orderBy('o.fecha', 'asc');

            $ordenes = $ordenesQuery->get();
            $ordenIds = $ordenes->pluck('id')->toArray();

            // Cargar items de todas las órdenes en una sola query
            $items = DB::table('orden_items as oi')
                ->join('productos as p', 'oi.producto_id', '=', 'p.id')
                ->whereIn('oi.orden_id', $ordenIds)
                ->where('oi.estado', '!=', 'cancelado')
                ->select('oi.id as item_id', 'oi.orden_id', 'p.id as producto_id', 'oi.cantidad', 'p.nombre', 'p.precio')
                ->get()
                ->groupBy('orden_id');

            // Combinar
            $ordenes = $ordenes->map(function ($o) use ($items) {
                $o->items = ($items->get($o->id) ?? collect())->toArray();
                return $o;
            });

            $pendientes = $ordenes->where('estado', 'pendiente')->values();
            $preparando = $ordenes->where('estado', 'preparando')->values();
            $completadas = DB::table('ordenes')->where('estado', 'completada')->whereDate('fecha', today())->count();

            return response()->json([
                'error' => false,
                'contadores' => [
                    'pendientes' => $pendientes->count(),
                    'preparando' => $preparando->count(),
                    'completadas' => $completadas,
                ],
                'ordenes_pendientes' => $pendientes,
                'ordenes_preparando' => $preparando,
            ]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/cocina/estado
     * Angular: POST /api/cocina.php?action=actualizar_estado
     * Body: { orden_id, estado: "preparando"|"completada" }
     */
    public function actualizarEstado(Request $request)
    {
        $request->validate([
            'orden_id' => 'required|integer|exists:ordenes,id',
            'estado' => 'required|string|in:pendiente,preparando,completada',
        ]);

        try {
            DB::table('ordenes')
                ->where('id', $request->orden_id)
                ->update(['estado' => $request->estado, 'updated_at' => now()]);

            return response()->json([
                'error' => false,
                'message' => 'Estado actualizado correctamente.',
                'nuevo_estado' => $request->estado,
            ]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/cocina/rechazar-item
     * Angular: POST /api/cocina.php?action=rechazar_item
     * Body: { orden_id, producto_id, motivo }
     */
    public function rechazarItem(Request $request)
    {
        $request->validate([
            'orden_id' => 'required|integer|exists:ordenes,id',
            'producto_id' => 'required|integer|exists:productos,id',
            'motivo' => 'required|string',
        ]);

        try {
            DB::table('orden_items')
                ->where('orden_id', $request->orden_id)
                ->where('producto_id', $request->producto_id)
                ->update(['estado' => 'cancelado', 'motivo_rechazo' => $request->motivo]);

            return response()->json(['error' => false, 'message' => 'Item rechazado correctamente.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
