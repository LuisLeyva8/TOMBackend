<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * ReservacionController
 *
 * Migración de: /api/reservaciones.php
 *
 * Angular llama:
 *   GET  /api/reservaciones.php?fecha=
 *   POST /api/reservaciones.php { action:"create", ... }
 *   POST /api/reservaciones.php { action:"update_estado", id, estado }
 *   POST /api/reservaciones.php { action:"edit", ... }
 *   POST /api/reservaciones.php { action:"delete", id }
 *
 * Respuesta GET (ReservacionesResponse interface Angular):
 * {
 *   "error": false,
 *   "reservaciones": [...]
 * }
 */
class ReservacionController extends Controller
{
    /**
     * GET /api/reservaciones?fecha=
     */
    public function index(Request $request)
    {
        try {
            $query = DB::table('reservaciones as r')
                ->join('mesas as m', 'r.mesa_id', '=', 'm.id')
                ->select(
                'r.id',
                'r.mesa_id',
                'm.numero as numero_mesa',
                'r.nombre_cliente',
                'r.fecha',
                'r.hora',
                'r.hora_fin',
                'r.hora_llegada',
                'r.hora_salida',
                'r.tipo',
                'r.personas',
                'r.estado',
                'r.created_at as fecha_creacion'
            )
                ->orderBy('r.hora');

            if ($request->filled('fecha')) {
                $query->where('r.fecha', $request->fecha);
            }

            return response()->json(['error' => false, 'reservaciones' => $query->get()]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/reservaciones
     * Body: { mesa_id, nombre_cliente, fecha, hora, personas, hora_fin? }
     */
    public function crear(Request $request)
    {
        $request->validate([
            'mesa_id' => 'required|integer|exists:mesas,id',
            'nombre_cliente' => 'required|string|max:100',
            'fecha' => 'required|date',
            'hora' => 'required|string',
            'personas' => 'required|integer|min:1',
            'hora_fin' => 'nullable|string',
        ]);

        try {
            $id = DB::table('reservaciones')->insertGetId([
                'mesa_id' => $request->mesa_id,
                'nombre_cliente' => $request->nombre_cliente,
                'fecha' => $request->fecha,
                'hora' => $request->hora,
                'hora_fin' => $request->hora_fin,
                'personas' => $request->personas,
                'estado' => 'pendiente',
                'created_at' => now(),
                'updated_at' => now(),
            ]);

            // Marcar mesa como reservada
            DB::table('mesas')->where('id', $request->mesa_id)->update(['estado' => 'reservada']);

            return response()->json(['error' => false, 'message' => 'Reservación creada.', 'id' => $id]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/reservaciones/{id}/estado
     * Body: { estado }
     */
    public function actualizarEstado(Request $request, int $id)
    {
        $request->validate(['estado' => 'required|string|in:pendiente,completada,cancelada,no_show']);

        try {
            $data = ['estado' => $request->estado, 'updated_at' => now()];

            if ($request->estado === 'completada') {
                $data['hora_llegada'] = now()->toTimeString();
            }
            elseif (in_array($request->estado, ['cancelada', 'no_show'])) {
                $data['hora_salida'] = now()->toTimeString();
            }

            DB::table('reservaciones')->where('id', $id)->update($data);

            return response()->json(['error' => false, 'message' => 'Estado de reservación actualizado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * PUT /api/reservaciones/{id}
     */
    public function actualizar(Request $request, int $id)
    {
        $request->validate([
            'mesa_id' => 'required|integer|exists:mesas,id',
            'nombre_cliente' => 'required|string|max:100',
            'fecha' => 'required|date',
            'hora' => 'required|string',
            'personas' => 'required|integer|min:1',
        ]);

        try {
            DB::table('reservaciones')->where('id', $id)->update([
                'mesa_id' => $request->mesa_id,
                'nombre_cliente' => $request->nombre_cliente,
                'fecha' => $request->fecha,
                'hora' => $request->hora,
                'hora_fin' => $request->hora_fin,
                'personas' => $request->personas,
                'updated_at' => now(),
            ]);

            return response()->json(['error' => false, 'message' => 'Reservación actualizada.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * DELETE /api/reservaciones/{id}
     */
    public function eliminar(Request $request, int $id)
    {
        try {
            $reservacion = DB::table('reservaciones')->find($id);
            DB::table('reservaciones')->where('id', $id)->delete();

            // Si no hay más reservaciones pendientes para esa mesa, liberarla
            if ($reservacion) {
                $pendientes = DB::table('reservaciones')
                    ->where('mesa_id', $reservacion->mesa_id)
                    ->where('estado', 'pendiente')
                    ->count();

                if ($pendientes === 0) {
                    DB::table('mesas')->where('id', $reservacion->mesa_id)
                        ->where('estado', 'reservada')
                        ->update(['estado' => 'libre']);
                }
            }

            return response()->json(['error' => false, 'message' => 'Reservación eliminada.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
