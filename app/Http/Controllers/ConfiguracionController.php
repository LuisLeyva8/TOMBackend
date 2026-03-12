<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use App\Models\Negocio;
use App\Models\Usuario;
use App\Models\Mesa;
use App\Models\Orden;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Storage;
use Illuminate\Support\Facades\Auth;

class ConfiguracionController extends Controller
{
    /**
     * Obtener información del negocio.
     */
    public function getNegocio()
    {
        $negocio = Negocio::first();

        if (!$negocio) {
            // Si no existe, crear uno por defecto
            $negocio = Negocio::create([
                'nombre' => 'Mi Negocio',
                'direccion' => '',
                'telefono' => '',
                'email' => '',
                'horario' => '',
                'tipo_asignacion_mesas' => 'estatica',
                'redes_sociales' => null
            ]);
        }

        return response()->json([
            'error' => false,
            'data' => $negocio
        ]);
    }

    /**
     * Actualizar información del negocio.
     */
    public function updateNegocio(Request $request)
    {
        $negocio = Negocio::first();
        if (!$negocio) {
            $negocio = new Negocio();
        }

        $old_tipo = $negocio->tipo_asignacion_mesas;
        $data = $request->all();

        // Si se envió logo pero es una URL completa (del frontend), limpiarla a ruta relativa
        if (isset($data['logo']) && str_contains($data['logo'], '/storage/')) {
            $parts = explode('/storage/', $data['logo']);
            $data['logo'] = '/storage/' . $parts[1];
        }

        // Manejo de logo si es Base64
        // Almacenar directamente la cadena Base64 en la base de datos
        // No decodificamos ni guardamos en Storage

        $negocio->fill($data);
        $negocio->save();

        // M-08: Guard para cambio de modo con órdenes activas
        if (isset($data['tipo_asignacion_mesas']) && $data['tipo_asignacion_mesas'] !== $old_tipo) {
            $force = filter_var($request->input('force', false), FILTER_VALIDATE_BOOLEAN);

            $estadosActivos = ['pendiente', 'preparacion', 'preparando', 'listo', 'entregado', 'por_pagar'];
            $ordenesActivas = Orden::whereIn('estado', $estadosActivos)->count();

            if ($ordenesActivas > 0 && !$force) {
                return response()->json([
                    'error' => true,
                    'requiere_confirmacion' => true,
                    'ordenes_activas' => $ordenesActivas,
                    'message' => "Hay $ordenesActivas orden(es) activa(s). Cambiar de modo cancelará todas. Envía force=true para confirmar."
                ], 409);
            }

            // 1. Reiniciar mesas (excepto las marcadas como reservadas)
            Mesa::where('estado', '!=', 'reservada')->update([
                'estado' => 'libre',
                'mesero_id' => null,
                'mesa_padre_id' => null
            ]);
            // Incluso las reservadas deben perder el mesero y el padre para el nuevo modo
            Mesa::where('estado', 'reservada')->update([
                'mesero_id' => null,
                'mesa_padre_id' => null
            ]);
            // 2. Cancelar órdenes activas si se confirmó con force=true
            if ($ordenesActivas > 0) {
                Orden::whereIn('estado', $estadosActivos)->update(['estado' => 'cancelada']);
            }
        }

        return response()->json([
            'error' => false,
            'message' => 'Configuración de negocio actualizada' . ($data['tipo_asignacion_mesas'] !== $old_tipo ? ' y estados reiniciados' : ''),
            'data' => $negocio
        ]);
    }

    /**
     * Obtener perfil del usuario autenticado.
     */
    public function getPerfil()
    {
        $usuario = Auth::user();

        // Transformar rutas relativas a URLs absolutas
        foreach (['foto', 'foto_perfil'] as $field) {
            if ($usuario->$field && str_starts_with($usuario->$field, '/storage/')) {
                $usuario->$field = url($usuario->$field);
            }
        }

        return response()->json([
            'error' => false,
            'data' => $usuario
        ]);
    }

    /**
     * Actualizar perfil del usuario.
     */
    public function updatePerfil(Request $request)
    {
        $usuario = Usuario::find(Auth::id());
        if (!$usuario) {
            return response()->json(['error' => true, 'message' => 'Usuario no encontrado'], 404);
        }

        $data = $request->only(['nombre', 'email', 'foto_perfil', 'password', 'tema']);

        // Si se envió foto_perfil pero es una URL completa (del frontend), limpiarla a ruta relativa
        if (isset($data['foto_perfil']) && str_contains($data['foto_perfil'], '/storage/')) {
            $parts = explode('/storage/', $data['foto_perfil']);
            $data['foto_perfil'] = '/storage/' . $parts[1];
        }

        if ($request->filled('password')) {
            $data['password'] = Hash::make($request->password);
        } else {
            unset($data['password']);
        }

        // Manejo de foto de perfil Base64
        // Almacenar directamente la cadena Base64 en la base de datos
        // No decodificamos ni guardamos en Storage

        // Mantener sincronía con la columna 'foto' por si se usa en otras partes (legacy)
        if (isset($data['foto_perfil'])) {
            $data['foto'] = $data['foto_perfil'];
        }

        $usuario->update($data);

        return response()->json([
            'error' => false,
            'message' => 'Perfil actualizado correctamente',
            'data' => $usuario
        ]);
    }
}
