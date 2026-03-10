<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use App\Models\Mesa;
use App\Models\Orden;
use Carbon\Carbon;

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
            DB::beginTransaction();

            $updateData = ['estado' => $request->estado];

            if ($request->estado === 'libre') {
                $updateData['mesero_id'] = null;
                $updateData['mesa_padre_id'] = null;

                // 1. Obtener info de la mesa para saber su número
                $mesa = DB::table('mesas')->where('id', $id)->first();

                if ($mesa) {
                    // 2. Liberar mesas que tengan a esta como padre
                    DB::table('mesas')->where('mesa_padre_id', $id)->update([
                        'estado' => 'libre',
                        'mesero_id' => null,
                        'mesa_padre_id' => null
                    ]);

                    // 3. Cancelar órdenes activas de esta mesa
                    DB::table('ordenes')
                        ->where('mesa', (string) $mesa->numero)
                        ->whereIn('estado', ['pendiente', 'preparacion', 'preparando', 'listo', 'entregado'])
                        ->update(['estado' => 'cancelada']);
                }
            }

            DB::table('mesas')->where('id', $id)->update($updateData);

            DB::commit();
            return response()->json(['error' => false, 'message' => 'Estado de mesa actualizado.']);
        } catch (\Throwable $e) {
            DB::rollBack();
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

    /**
     * GET /api/mesas/disponibles
     * (Retorna solo las mesas libres para el flujo dinámico)
     */
    public function getDisponibles()
    {
        try {
            $mesas = DB::table('mesas')->where('estado', 'libre')->orderBy('numero')->get();
            return response()->json(['error' => false, 'mesas' => $mesas]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/mesero/abrir-mesa
     * (Asignación dinámica de mesas para meseros)
     */
    public function abrirMesa(Request $request)
    {
        $request->validate([
            'mesa_ids' => 'required|array',
            'mesa_ids.*' => 'integer|exists:mesas,id',
            'personas' => 'required|integer|min:1'
        ]);

        try {
            DB::beginTransaction();
            $mesero_id = $request->user()->id;
            $mesa_ids = $request->mesa_ids;
            $primary_mesa_id = $mesa_ids[0];
            $personas = $request->personas;

            $mesas = DB::table('mesas')->whereIn('id', $mesa_ids)->lockForUpdate()->get();

            if ($mesas->count() !== count($mesa_ids)) {
                throw new \Exception("Algunas mesas no existen.");
            }

            foreach ($mesas as $mesa) {
                if ($mesa->estado !== 'libre') {
                    throw new \Exception("La mesa {$mesa->numero} ya no está disponible.");
                }
            }

            $primary_mesa = $mesas->firstWhere('id', $primary_mesa_id);

            // Marcar todas como ocupadas y asignadas al mesero
            DB::table('mesas')->whereIn('id', $mesa_ids)->update([
                'estado' => 'ocupada',
                'mesero_id' => $mesero_id
            ]);

            // Si hay más de una, unirlas
            if (count($mesa_ids) > 1) {
                // array_slice excluye la principal
                DB::table('mesas')->whereIn('id', array_slice($mesa_ids, 1))->update([
                    'mesa_padre_id' => $primary_mesa_id
                ]);
            }

            // Crear una orden inicial vacía para registrar las personas y la fecha.
            $orden_id = DB::table('ordenes')->insertGetId([
                'mesero_id' => $mesero_id,
                'mesa' => (string) $primary_mesa->numero,
                'mesa_id' => $primary_mesa->id,
                'personas' => $personas,
                'estado' => 'pendiente',
                'total' => 0,
                // El timestamp fecha se llena automático si BD lo permite, pero mejor explícito
                'fecha' => now()
            ]);

            DB::commit();
            return response()->json([
                'error' => false,
                'message' => 'Mesa(s) asignada(s) correctamente.',
                'orden_id' => $orden_id
            ]);
        } catch (\Throwable $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    /**
     * POST /api/mesero/cambiar-mesa
     * Mueve una orden de una mesa (o grupo de mesas) a otra.
     */
    public function cambiarMesa(Request $request)
    {
        $request->validate([
            'mesa_actual_id' => 'required|integer|exists:mesas,id',
            'nueva_mesa_id' => 'nullable|integer|exists:mesas,id',
            'nuevas_mesas_ids' => 'nullable|array',
            'nuevas_mesas_ids.*' => 'integer|exists:mesas,id',
        ]);

        try {
            DB::beginTransaction();

            $mesa_actual = DB::table('mesas')->where('id', $request->mesa_actual_id)->lockForUpdate()->first();

            $nuevas_mesas_ids = $request->nuevas_mesas_ids;
            if (!$nuevas_mesas_ids && $request->nueva_mesa_id) {
                $nuevas_mesas_ids = [$request->nueva_mesa_id];
            }

            if (empty($nuevas_mesas_ids)) {
                throw new \Exception("Debe especificar al menos una mesa de destino.");
            }

            $primary_nueva_mesa_id = $nuevas_mesas_ids[0];

            $nuevas_mesas = DB::table('mesas')->whereIn('id', $nuevas_mesas_ids)->lockForUpdate()->get();

            foreach ($nuevas_mesas as $NM) {
                if ($NM->estado !== 'libre') {
                    throw new \Exception("La mesa destino {$NM->numero} no está libre.");
                }
            }

            // 1. Encontrar orden activa en la mesa actual
            $orden = DB::table('ordenes')
                ->where('mesa', (string) $mesa_actual->numero)
                ->whereIn('estado', ['pendiente', 'preparacion', 'preparando', 'listo', 'entregado', 'por_pagar'])
                ->first();

            $primary_nueva_mesa = $nuevas_mesas->firstWhere('id', $primary_nueva_mesa_id);

            if ($orden) {
                DB::table('ordenes')->where('id', $orden->id)->update([
                    'mesa' => (string) $primary_nueva_mesa->numero,
                    'mesa_id' => $primary_nueva_mesa->id
                ]);
            }

            // 2. Liberar mesa(s) actual(es) (la principal y las hijas)
            DB::table('mesas')
                ->where('id', $mesa_actual->id)
                ->orWhere('mesa_padre_id', $mesa_actual->id)
                ->update([
                    'estado' => 'libre',
                    'mesero_id' => null,
                    'mesa_padre_id' => null
                ]);

            // 3. Ocupar nueva(s) mesa(s)
            DB::table('mesas')->whereIn('id', $nuevas_mesas_ids)->update([
                'estado' => 'ocupada',
                'mesero_id' => $mesa_actual->mesero_id
            ]);

            // Unir si son varias
            if (count($nuevas_mesas_ids) > 1) {
                DB::table('mesas')->whereIn('id', array_slice($nuevas_mesas_ids, 1))->update([
                    'mesa_padre_id' => $primary_nueva_mesa_id
                ]);
            }

            DB::commit();
            return response()->json(['error' => false, 'message' => 'Cambio de mesa realizado con éxito.']);
        } catch (\Throwable $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }
}
