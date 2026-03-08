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
                ->select('id', 'nombre', 'descripcion', 'precio', 'categoria', 'imagen_path as imagen', 'habilitado')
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
     * POST /api/productos (crear) — multipart/form-data
     * Body: FormData con action="create" + campos + imagen opcional
     */
    public function crear(Request $request)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'precio' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50',
            'imagen' => 'nullable|image|max:2048',
        ]);

        try {
            $imagenPath = null;
            if ($request->hasFile('imagen')) {
                $imagenPath = $request->file('imagen')->store('productos', 'public');
            }

            $id = DB::table('productos')->insertGetId([
                'nombre' => $request->nombre,
                'descripcion' => $request->descripcion ?? '',
                'precio' => $request->precio,
                'categoria' => $request->categoria,
                'imagen_path' => $imagenPath,
                'habilitado' => 1,
                'created_at' => now(),
                'updated_at' => now(),
            ]);

            return response()->json(['error' => false, 'message' => 'Producto creado.', 'id' => $id]);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/productos/{id} (actualizar) — multipart/form-data
     */
    public function actualizar(Request $request, int $id)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'precio' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50',
            'imagen' => 'nullable|image|max:2048',
        ]);

        try {
            $data = [
                'nombre' => $request->nombre,
                'descripcion' => $request->descripcion ?? '',
                'precio' => $request->precio,
                'categoria' => $request->categoria,
                'updated_at' => now(),
            ];

            if ($request->hasFile('imagen')) {
                $existente = DB::table('productos')->where('id', $id)->value('imagen_path');
                if ($existente)
                    Storage::disk('public')->delete($existente);
                $data['imagen_path'] = $request->file('imagen')->store('productos', 'public');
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
            DB::table('productos')->where('id', $id)->update(['habilitado' => $request->habilitado, 'updated_at' => now()]);
            return response()->json(['error' => false, 'message' => 'Estado del producto actualizado.']);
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
            $existente = DB::table('productos')->where('id', $id)->value('imagen_path');
            if ($existente)
                Storage::disk('public')->delete($existente);

            DB::table('productos')->where('id', $id)->delete();
            return response()->json(['error' => false, 'message' => 'Producto eliminado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 500);
        }
    }
}
