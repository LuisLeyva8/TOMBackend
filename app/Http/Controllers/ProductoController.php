<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Storage;

/**
 * ProductoController
 *
 * Migración de: /api/productos.php
 *
 * Angular ProductsService llama:
 *   GET  /api/productos.php                       → lista productos
 *   POST /api/productos.php { action:"create", FormData }
 *   POST /api/productos.php { action:"update", FormData }
 *   POST /api/productos.php { action:"toggle", id, habilitado }
 *   POST /api/productos.php { action:"delete", id }
 *
 * Respuesta GET (ProductsResponse interface Angular):
 * {
 *   "error": false,
 *   "productos": [...],
 *   "categorias": [...]
 * }
 */
class ProductoController extends Controller
{
    /**
     * GET /api/productos
     */
    public function index(Request $request)
    {
        try {
            $productos = DB::table('productos')
                ->select('id', 'nombre', 'descripcion', 'precio', 'categoria', 'imagen as imagen', 'habilitado')
                ->orderBy('categoria')
                ->orderBy('nombre')
                ->get();

            $categorias = $productos->pluck('categoria')->unique()->filter()->values()->toArray();

            return response()->json(['error' => false, 'productos' => $productos, 'categorias' => $categorias]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/productos (crear)
     */
    public function crear(Request $request)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'precio' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50',
            'imagen' => 'nullable|string', // Cambiado a string para Base64
        ]);

        try {
            $id = DB::table('productos')->insertGetId([
                'nombre' => $request->nombre,
                'descripcion' => $request->descripcion ?? '',
                'precio' => $request->precio,
                'categoria' => $request->categoria,
                'imagen' => $request->imagen, // Almacenar Base64 directamente
                'habilitado' => 1,
            ]);

            return response()->json(['error' => false, 'message' => 'Producto creado.', 'id' => $id]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/productos/{id} (actualizar)
     */
    public function actualizar(Request $request, int $id)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'precio' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50',
            'imagen' => 'nullable|string', // Cambiado a string para Base64
        ]);

        try {
            $data = [
                'nombre' => $request->nombre,
                'descripcion' => $request->descripcion ?? '',
                'precio' => $request->precio,
                'categoria' => $request->categoria,
            ];

            // Si viene una imagen (Base64) o se explícitamente se quiere remover
            if ($request->has('imagen')) {
                $data['imagen'] = $request->imagen;
            }

            if ($request->input('remove_imagen') === 'true' || $request->input('remove_imagen') === true) {
                $data['imagen'] = null;
            }

            DB::table('productos')->where('id', $id)->update($data);

            return response()->json(['error' => false, 'message' => 'Producto actualizado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/productos/{id}/toggle
     * Body: { habilitado: 0|1 }
     */
    public function toggle(Request $request, int $id)
    {
        $request->validate(['habilitado' => 'required|integer|in:0,1']);

        try {
            DB::table('productos')->where('id', $id)->update(['habilitado' => $request->habilitado]);
            return response()->json(['error' => false, 'message' => 'Estado del producto actualizado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/productos/{id}/toggle-menu
     * Body: { show_in_menu: 0|1 }
     */
    public function toggleMenu(Request $request, int $id)
    {
        $request->validate(['show_in_menu' => 'required|integer|in:0,1']);

        try {
            DB::table('productos')->where('id', $id)->update(['show_in_menu' => $request->show_in_menu]);
            return response()->json(['error' => false, 'message' => 'Estado en menú actualizado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * DELETE /api/productos/{id}
     */
    public function eliminar(int $id)
    {
        try {
            // Ya no eliminamos del storage físico ya que es Base64
            DB::table('productos')->where('id', $id)->delete();
            return response()->json(['error' => false, 'message' => 'Producto eliminado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
