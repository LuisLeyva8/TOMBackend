<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * MesaController
 *
 * Migración de: /api/mesas.php
 *
 * Angular llama:
 *   GET  /api/mesas.php?estado=libre|ocupada|todos  → lista mesas
 *   POST /api/mesas.php { action:"create", numero, capacidad }
 *   POST /api/mesas.php { action:"delete", id }
 *   POST /api/mesas.php { action:"update_estado", id, estado }
 *
 * Respuesta GET (MesasResponse interface Angular):
 * {
 *   "error": false,
 *   "mesas": [...],
 *   "stats": { "libre": N, "ocupada": N, "reservada": N, "mantenimiento": N, "total": N }
 * }
 */
class MesaController extends Controller
{
    /**
     * GET /api/mesas?estado=
     */
    public function index(Request $request)
    {
        try {
            $query = DB::table('mesas as m')
                ->leftJoin('usuarios as u', 'm.mesero_id', '=', 'u.id')
                ->select(
                    'm.id',
                    'm.numero',
                    'm.capacidad',
                    'm.estado',
                    'm.mesero_id',
                    'u.nombre as mesero_nombre',
                    'u.apellido as mesero_apellido',
                    DB::raw('(SELECT COUNT(*) FROM ordenes WHERE mesa = CAST(m.numero AS CHAR) AND estado NOT IN ("cancelada", "completada")) as num_ordenes')
                )
                ->orderBy('m.numero');

            if ($request->filled('estado') && $request->estado !== 'todos') {
                $query->where('m.estado', $request->estado);
            }

            $mesas = $query->get()->map(function ($m) {
                // Combinar nombre y apellido si es posible
                if (isset($m->mesero_nombre)) {
                    $m->mesero_nombre_completo = trim($m->mesero_nombre . ' ' . ($m->mesero_apellido ?? ''));
                } else {
                    $m->mesero_nombre_completo = null;
                }
                return $m;
            });

            // Calcular stats
            $all = DB::table('mesas')->select('estado')->get();
            $stats = [
                'libre' => $all->where('estado', 'libre')->count(),
                'ocupada' => $all->where('estado', 'ocupada')->count(),
                'reservada' => $all->where('estado', 'reservada')->count(),
                'mantenimiento' => $all->where('estado', 'mantenimiento')->count(),
                'total' => $all->count(),
            ];

            return response()->json(['error' => false, 'mesas' => $mesas, 'stats' => $stats]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/mesas
     * Angular: POST /api/mesas.php { action:"create", numero, capacidad }
     */
    public function crear(Request $request)
    {
        $request->validate([
            'numero' => 'required|integer|min:1|unique:mesas,numero',
            'capacidad' => 'required|integer|min:1',
        ]);

        try {
            $id = DB::table('mesas')->insertGetId([
                'numero' => $request->numero,
                'capacidad' => $request->capacidad,
                'estado' => 'libre',
            ]);

            return response()->json(['error' => false, 'message' => 'Mesa creada correctamente.', 'id' => $id]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/mesas/{id}/estado
     * Angular: POST /api/mesas.php { action:"update_estado", id, estado }
     */
    public function actualizarEstado(Request $request, int $id)
    {
        $request->validate(['estado' => 'required|string|in:libre,ocupada,reservada,mantenimiento']);

        try {
            DB::table('mesas')->where('id', $id)->update(['estado' => $request->estado]);
            return response()->json(['error' => false, 'message' => 'Estado de mesa actualizado.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * DELETE /api/mesas/{id}
     * Angular: POST /api/mesas.php { action:"delete", id }
     */
    public function eliminar(Request $request, int $id)
    {
        try {
            DB::table('mesas')->where('id', $id)->delete();
            return response()->json(['error' => false, 'message' => 'Mesa eliminada correctamente.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/mesas/{id}/asignar
     */
    public function asignarMesero(Request $request, int $id)
    {
        $request->validate([
            'mesero_id' => 'nullable|integer|exists:usuarios,id'
        ]);

        try {
            DB::table('mesas')->where('id', $id)->update([
                'mesero_id' => $request->mesero_id
            ]);

            return response()->json(['error' => false, 'message' => 'Mesa asignada correctamente.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/mesas/{id}/reasignar
     */
    public function reasignarMesero(Request $request, int $id)
    {
        $request->validate([
            'mesero_id' => 'required|integer|exists:usuarios,id'
        ]);

        try {
            DB::beginTransaction();

            // 1. Asignar la mesa
            DB::table('mesas')->where('id', $id)->update([
                'mesero_id' => $request->mesero_id
            ]);

            $mesa = DB::table('mesas')->where('id', $id)->first();

            // 2. Transferir cualquier orden activa de esta mesa al nuevo mesero
            if ($mesa) {
                DB::table('ordenes')
                    ->where('mesa', (string) $mesa->numero)
                    ->whereIn('estado', ['pendiente', 'preparacion', 'preparando', 'listo', 'por_pagar', 'entregado']) // omitimos completada y cancelada
                    ->update([
                        'mesero_id' => $request->mesero_id
                    ]);
            }

            DB::commit();

            return response()->json(['error' => false, 'message' => 'Mesa reasignada y órdenes transferidas correctamente.']);
        } catch (\Throwable $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
