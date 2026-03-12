<?php

namespace App\Http\Traits;

use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Request;
use Illuminate\Support\Facades\Log;
use Carbon\Carbon;

trait Loggable
{
    /**
     * Registra una acción en la tabla log_actividad.
     *
     * @param int $userId ID del usuario que realiza la acción.
     * @param string $accion Descripción breve de la acción.
     * @param mixed $detalles Detalles adicionales (se guardarán como JSON).
     * @return void
     */
    protected function logActividad($userId, $accion, $detalles = null)
    {
        try {
            DB::table('log_actividad')->insert([
                'user_id' => $userId,
                'accion' => $accion,
                'detalles' => is_string($detalles) ? $detalles : json_encode($detalles),
                'ip' => Request::ip(),
                'fecha' => Carbon::now(),
            ]);
        } catch (\Exception $e) {
            // No bloqueamos la operación principal si falla el log
            Log::error("Error registrando log de actividad: " . $e->getMessage());
        }
    }
}
