<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

class ChefSuggestionController extends Controller
{
    /**
     * GET /api/suggestions
     */
    public function index()
    {
        try {
            $suggestions = DB::table('chef_suggestions')
                ->where('status', 'pending')
                ->orderBy('created_at', 'desc')
                ->get();

            return response()->json(['error' => false, 'suggestions' => $suggestions]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/suggestions
     */
    public function store(Request $request)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'precio' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50'
        ]);

        try {
            $id = DB::table('chef_suggestions')->insertGetId([
                'nombre' => $request->nombre,
                'descripcion' => $request->descripcion ?? '',
                'precio' => $request->precio,
                'categoria' => $request->categoria,
                'imagen' => $request->imagen,
                'status' => 'pending',
                'created_at' => now(),
                'updated_at' => now(),
            ]);

            return response()->json(['error' => false, 'message' => 'Sugerencia enviada.', 'id' => $id]);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/suggestions/{id}/accept
     */
    public function accept($id)
    {
        try {
            DB::beginTransaction();

            $suggestion = DB::table('chef_suggestions')->where('id', $id)->first();

            if (!$suggestion) {
                return response()->json(['error' => true, 'message' => 'Sugerencia no encontrada.'], 404);
            }

            // Crear el producto
            $productoId = DB::table('productos')->insertGetId([
                'nombre' => $suggestion->nombre,
                'descripcion' => $suggestion->descripcion,
                'precio' => $suggestion->precio,
                'categoria' => $suggestion->categoria,
                'imagen' => $suggestion->imagen,
                'habilitado' => 1,
                'show_in_menu' => 1
            ]);

            // Actualizar estado de la sugerencia
            DB::table('chef_suggestions')->where('id', $id)->update([
                'status' => 'accepted',
                'updated_at' => now()
            ]);

            DB::commit();

            return response()->json(['error' => false, 'message' => 'Sugerencia aceptada y producto creado.', 'producto_id' => $productoId]);
        } catch (\Throwable $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/suggestions/{id}/reject
     */
    public function reject($id)
    {
        try {
            DB::table('chef_suggestions')->where('id', $id)->update([
                'status' => 'rejected',
                'updated_at' => now()
            ]);

            return response()->json(['error' => false, 'message' => 'Sugerencia rechazada.']);
        } catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
