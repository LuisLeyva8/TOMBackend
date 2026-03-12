<?php

namespace App\Http\Middleware;

use Closure;
use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * M-09: Middleware para validación de rol en tiempo real contra la BD.
 *
 * El JWT puede estar desactualizado si el admin cambió el rol del usuario
 * después de que este inició sesión. Este middleware valida el rol actual del
 * usuario directamente desde la BD en cada request autenticado.
 *
 * Uso en routes: ->middleware('validar.rol:1,3') // Solo Admin o Caja
 */
class ValidarRolUsuario
{
    public function handle(Request $request, Closure $next, ...$rolesPermitidos)
    {
        $user = $request->user();

        if (!$user) {
            return response()->json([
                'error' => true,
                'message' => 'No autenticado'
            ], 401);
        }

        // Si se especificaron roles, verificar contra BD (no solo el JWT)
        if (!empty($rolesPermitidos)) {
            // M-09: Consulta directa a BD para obtener rol actual (previene JWT stale data)
            $rolActual = DB::table('usuarios')
                ->where('id', $user->id)
                ->where('activo', 1)
                ->value('categoria_id');

            if ($rolActual === null) {
                return response()->json([
                    'error' => true,
                    'message' => 'Usuario inactivo o no encontrado'
                ], 403);
            }

            if (!in_array((int) $rolActual, array_map('intval', $rolesPermitidos))) {
                return response()->json([
                    'error' => true,
                    'message' => 'No tienes permiso para esta acción'
                ], 403);
            }
        }

        return $next($request);
    }
}
