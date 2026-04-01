<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Schema;

/**
 * EmpleadoController
 *
 * Migración de: /api/empleados.php
 *
 * Angular llama:
 *   GET  /api/empleados.php?action=all       → lista empleados + logs
 *   POST /api/empleados.php?action=create    → crear empleado
 *   POST /api/empleados.php?action=update    → actualizar empleado
 *   POST /api/empleados.php?action=delete    → eliminar empleado
 *
 * Respuesta lista (EmpleadosResponse interface Angular):
 * {
 *   "error": false,
 *   "empleados": [...],
 *   "logs": [...]
 * }
 */
class EmpleadoController extends Controller
{
    /**
     * GET /api/empleados
     * Retorna todos los empleados + logs de login recientes
     */
    public function index(Request $request)
    {
        try {
            $empleados = DB::table('usuarios as u')
                ->leftJoin('categorias as c', 'u.categoria_id', '=', 'c.id')
                ->where('u.estado', '=', 'activo')
                ->select(
                    'u.id',
                    'u.usuario',
                    'u.nombre',
                    'u.email',
                    'u.telefono',
                    'u.categoria_id',
                    DB::raw('COALESCE(c.nombre, "Sin categoría") as categoria_nombre'),
                    'u.estado',
                    'u.foto',
                    'u.ultimo_login',
                    DB::raw('0 as total_logins'),
                    DB::raw('0 as intentos_fallidos')
                )
                ->orderBy('u.nombre')
                ->get();

            // Obtener IDs de usuarios con huella registrada (solo si la tabla existe)
            $usuariosConHuella = [];
            if (Schema::hasTable('biometric_credentials')) {
                $usuariosConHuella = DB::table('biometric_credentials')
                    ->distinct()
                    ->pluck('usuario_id')
                    ->toArray();
            }

            // Calcular stats de login por usuario
            $loginStats = DB::table('login_logs')
                ->select(
                    'usuario_id',
                    DB::raw('SUM(CASE WHEN estado = "success" THEN 1 ELSE 0 END) as total_logins'),
                    DB::raw('SUM(CASE WHEN estado = "failed" THEN 1 ELSE 0 END) as intentos_fallidos')
                )
                ->groupBy('usuario_id')
                ->get()
                ->keyBy('usuario_id');

            $empleados = $empleados->map(function ($e) use ($loginStats, $usuariosConHuella) {
                $stats = $loginStats->get($e->id);
                $e->total_logins = $stats ? (int) $stats->total_logins : 0;
                $e->intentos_fallidos = $stats ? (int) $stats->intentos_fallidos : 0;
                $e->has_biometric = in_array($e->id, $usuariosConHuella);

                // Transformar ruta relativa de foto a URL absoluta si es necesario
                if ($e->foto && str_starts_with($e->foto, '/storage/')) {
                    $e->foto = url($e->foto);
                }

                return $e;
            });

            $loginLogs = DB::table('login_logs as l')
                ->join('usuarios as u', 'l.usuario_id', '=', 'u.id')
                ->select(
                    'l.id',
                    'l.fecha',
                    'l.ip',
                    'l.estado',
                    'u.usuario',
                    'u.nombre',
                    'u.categoria_id'
                );

            $actividadLogs = DB::table('log_actividad as la')
                ->join('usuarios as u', 'la.user_id', '=', 'u.id')
                ->select(
                    'la.id',
                    'la.fecha',
                    'la.ip',
                    'la.accion as estado', // Usamos 'estado' para mapear a la interfaz de Angular
                    'u.usuario',
                    'u.nombre',
                    'u.categoria_id'
                );

            $logs = $loginLogs->union($actividadLogs)
                ->orderBy('fecha', 'desc')
                ->limit(100)
                ->get();

            // Mapear nombres de categorías
            $categorias = DB::table('categorias')->pluck('nombre', 'id');
            $logs = $logs->map(function ($l) use ($categorias) {
                $l->categoria_nombre = $categorias->get($l->categoria_id) ?? 'Sin categoría';
                return $l;
            });

            return response()->json([
                'error' => false,
                'empleados' => $empleados,
                'logs' => $logs,
            ]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/empleados
     * Crear nuevo empleado/usuario
     * Body: { usuario, nombre, email, telefono, categoria_id, password }
     */
    public function crear(Request $request)
    {
        $request->validate([
            'usuario' => 'required|string|max:50|unique:usuarios,usuario',
            'nombre' => 'required|string|max:100',
            'email' => 'nullable|email|max:100',
            'telefono' => 'nullable|string|max:20',
            'categoria_id' => 'required|integer|exists:categorias,id',
            'password' => 'required|string|min:6',
        ]);

        try {
            $id = DB::table('usuarios')->insertGetId([
                'usuario' => $request->usuario,
                'nombre' => $request->nombre,
                'email' => $request->email,
                'telefono' => $request->telefono,
                'categoria_id' => $request->categoria_id,
                'password' => Hash::make($request->password),
                'estado' => 'activo',
                'foto' => $request->foto,
            ]);

            return response()->json([
                'error' => false,
                'message' => 'Empleado creado exitosamente.',
                'id' => $id,
            ]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        } finally {
            if (isset($id)) {
                // Registrar actividad
                DB::table('log_actividad')->insert([
                    'user_id' => auth()->id() ?? 1, // Fallback a admin si no se detecta auth
                    'accion' => 'creacion_empleado',
                    'ip' => $request->ip(),
                    'detalles' => "ID: $id, Usuario: " . $request->usuario,
                    'fecha' => now()
                ]);
            }
        }
    }

    /**
     * PUT /api/empleados/{id}
     * Actualizar empleado existente
     */
    public function actualizar(Request $request, int $id)
    {
        $request->validate([
            'usuario' => "required|string|max:50|unique:usuarios,usuario,{$id}",
            'nombre' => 'required|string|max:100',
            'email' => 'nullable|email|max:100',
            'telefono' => 'nullable|string|max:20',
            'categoria_id' => 'required|integer|exists:categorias,id',
            'estado' => 'nullable|string|in:activo,inactivo',
        ]);

        try {
            $data = [
                'usuario' => $request->usuario,
                'nombre' => $request->nombre,
                'email' => $request->email,
                'telefono' => $request->telefono,
                'categoria_id' => $request->categoria_id,
                'estado' => $request->input('estado', 'activo'),
                'foto' => $request->input('foto', null) ?: DB::raw('foto'),
            ];

            // Only update "foto" if it's explicitly provided in the request
            if ($request->has('foto')) {
                $data['foto'] = $request->foto;
            } else {
                unset($data['foto']);
            }

            if ($request->filled('password')) {
                $data['password'] = Hash::make($request->password);
            }

            DB::table('usuarios')->where('id', $id)->update($data);

            // Registrar actividad
            DB::table('log_actividad')->insert([
                'user_id' => auth()->id() ?? 1,
                'accion' => 'actualizacion_empleado',
                'ip' => $request->ip(),
                'detalles' => "ID: $id, Usuario: " . $request->usuario,
                'fecha' => now()
            ]);

            return response()->json(['error' => false, 'message' => 'Empleado actualizado correctamente.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * DELETE /api/empleados/{id}
     * Eliminar (desactivar) empleado
     */
    public function eliminar(Request $request, int $id)
    {
        try {
            // Soft delete: marcar como inactivo
            DB::table('usuarios')->where('id', $id)->update([
                'estado' => 'inactivo',
            ]);

            // Registrar actividad
            DB::table('log_actividad')->insert([
                'user_id' => auth()->id() ?? 1,
                'accion' => 'eliminacion_empleado',
                'ip' => $request->ip(),
                'detalles' => "ID: $id",
                'fecha' => now()
            ]);

            return response()->json(['error' => false, 'message' => 'Empleado eliminado correctamente.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
