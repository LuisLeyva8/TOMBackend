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
            $query = DB::table('mesas')
                ->select('id', 'numero', 'capacidad', 'estado',
                DB::raw('(SELECT COUNT(*) FROM ordenes WHERE mesa_id = mesas.id) as num_ordenes'),
                'updated_at as ultima_actualizacion'
            )
                ->orderBy('numero');

            if ($request->filled('estado') && $request->estado !== 'todos') {
                $query->where('estado', $request->estado);
            }

            $mesas = $query->get();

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
        }
        catch (\Throwable $e) {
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
                'created_at' => now(),
                'updated_at' => now(),
            ]);

            return response()->json(['error' => false, 'message' => 'Mesa creada correctamente.', 'id' => $id]);
        }
        catch (\Throwable $e) {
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
            DB::table('mesas')->where('id', $id)->update(['estado' => $request->estado, 'updated_at' => now()]);
            return response()->json(['error' => false, 'message' => 'Estado de mesa actualizado.']);
        }
        catch (\Throwable $e) {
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
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
