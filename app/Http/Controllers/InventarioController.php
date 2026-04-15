<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;

/**
 * InventarioController
 *
 * Migración de: /api/inventario.php
 *
 * Angular InventarioService usa GET/POST/PUT/DELETE/PATCH sobre el mismo endpoint.
 *
 * Respuesta lista (ListaInventarioResp interface Angular):
 * {
 *   "success": true,
 *   "items": [...],
 *   "stats": { "total_items": N, "total_valor": N, "stock_critico": N, "stock_bajo": N }
 * }
 */
class InventarioController extends Controller
{
    /**
     * GET /api/inventario (con filtros opcionales)
     * GET /api/inventario?buscar=&categoria=&stock_critico=1
     */
    public function index(Request $request)
    {
        try {
            $query = DB::table('inventario')
                ->select(
                'id', 'nombre', 'descripcion', 'cantidad', 'unidad_medida',
                'precio_unitario', 'categoria', 'stock_minimo', 'fecha_actualizacion',
                'proveedor', 'codigo', 'ubicacion', 'fecha_caducidad', 'vincular_stock'
            );

            if ($request->filled('buscar')) {
                $q = '%' . $request->buscar . '%';
                $query->where(function ($qy) use ($q) {
                    $qy->where('nombre', 'like', $q)->orWhere('codigo', 'like', $q)->orWhere('proveedor', 'like', $q);
                });
            }

            if ($request->filled('categoria')) {
                $query->where('categoria', $request->categoria);
            }

            if ($request->input('stock_critico') == '1') {
                $query->whereRaw('cantidad <= stock_minimo');
            }

            $items = $query->orderBy('nombre')->get();

            // Stats
            $allItems = DB::table('inventario')->select('cantidad', 'precio_unitario', 'stock_minimo')->get();
            $stats = [
                'total_items' => $allItems->count(),
                'total_valor' => round($allItems->sum(fn($i) => $i->cantidad * $i->precio_unitario), 2),
                'stock_critico' => $allItems->filter(fn($i) => $i->cantidad <= $i->stock_minimo)->count(),
                'stock_bajo' => $allItems->filter(fn($i) => $i->cantidad <= ($i->stock_minimo * 1.5))->count(),
            ];

            return response()->json(['success' => true, 'items' => $items, 'stats' => $stats]);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * GET /api/inventario/{id}
     */
    public function show(int $id)
    {
        try {
            $item = DB::table('inventario')->find($id);
            if (!$item)
                return response()->json(['success' => false, 'message' => 'Item no encontrado.'], 404);
            return response()->json(['success' => true, 'item' => $item]);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * GET /api/inventario/categorias
     */
    public function categorias()
    {
        try {
            $categorias = DB::table('inventario')->distinct()->orderBy('categoria')->pluck('categoria')->filter()->values()->toArray();
            return response()->json(['success' => true, 'categorias' => $categorias]);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * GET /api/inventario/{id}/historial
     */
    public function historial(int $id)
    {
        try {
            $movimientos = DB::table('movimientos_inventario as mi')
                ->join('usuarios as u', 'mi.usuario_id', '=', 'u.id')
                ->where('mi.inventario_id', $id)
                ->select('mi.id', 'mi.inventario_id', 'mi.tipo_movimiento', 'mi.cantidad', 'mi.fecha', 'mi.usuario_id', 'u.nombre as usuario_nombre', 'mi.motivo', 'mi.documento_referencia')
                ->orderBy('mi.fecha', 'desc')
                ->get();

            return response()->json(['success' => true, 'movimientos' => $movimientos]);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * POST /api/inventario (crear)
     */
    public function crear(Request $request)
    {
        $request->validate([
            'nombre' => 'required|string|max:100',
            'cantidad' => 'required|numeric|min:0',
            'unidad_medida' => 'required|string|max:20',
            'precio_unitario' => 'required|numeric|min:0',
            'categoria' => 'required|string|max:50',
            'stock_minimo' => 'required|numeric|min:0',
            'fecha_caducidad' => 'nullable|date',
            'vincular_stock' => 'boolean',
        ]);

        try {
            $id = DB::table('inventario')->insertGetId(
                $request->only(['nombre', 'descripcion', 'cantidad', 'unidad_medida', 'precio_unitario', 'categoria', 'stock_minimo', 'proveedor', 'codigo', 'ubicacion', 'fecha_caducidad', 'vincular_stock'])
            );

            $item = DB::table('inventario')->find($id);
            return response()->json(['success' => true, 'item' => $item, 'message' => 'Item creado correctamente.']);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * PUT /api/inventario/{id} (editar)
     */
    public function actualizar(Request $request, int $id)
    {
        try {
            DB::table('inventario')->where('id', $id)->update(
                $request->only(['nombre', 'descripcion', 'cantidad', 'unidad_medida', 'precio_unitario', 'categoria', 'stock_minimo', 'proveedor', 'codigo', 'ubicacion', 'fecha_caducidad', 'vincular_stock'])
            );

            $item = DB::table('inventario')->find($id);
            return response()->json(['success' => true, 'item' => $item, 'message' => 'Item actualizado.']);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * DELETE /api/inventario/{id}
     */
    public function eliminar(int $id)
    {
        try {
            DB::table('inventario')->where('id', $id)->delete();
            return response()->json(['success' => true, 'message' => 'Item eliminado correctamente.']);
        }
        catch (\Throwable $e) {
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }

    /**
     * PATCH /api/inventario/movimiento (registrar movimiento)
     * Body: { inventario_id, tipo_movimiento, cantidad, motivo, documento_referencia? }
     */
    public function registrarMovimiento(Request $request)
    {
        $request->validate([
            'inventario_id' => 'required|integer|exists:inventario,id',
            'tipo_movimiento' => 'required|string|in:entrada,salida,ajuste',
            'cantidad' => 'required|numeric|min:0.01',
            'motivo' => 'required|string',
        ]);

        DB::beginTransaction();
        try {
            $item = DB::table('inventario')->find($request->inventario_id);
            $nuevaCantidad = match ($request->tipo_movimiento) {
                    'entrada' => $item->cantidad + $request->cantidad,
                    'salida' => max(0, $item->cantidad - $request->cantidad),
                    'ajuste' => $request->cantidad,
                };

            DB::table('inventario')->where('id', $request->inventario_id)->update([
                'cantidad' => $nuevaCantidad,
                'fecha_actualizacion' => now(),
            ]);

            DB::table('movimientos_inventario')->insert([
                'inventario_id' => $request->inventario_id,
                'tipo_movimiento' => $request->tipo_movimiento,
                'cantidad' => $request->cantidad,
                'usuario_id' => $request->user()->id,
                'motivo' => $request->motivo,
                'documento_referencia' => $request->documento_referencia,
                'fecha' => now(),
            ]);

            DB::commit();
            $item = DB::table('inventario')->find($request->inventario_id);
            return response()->json(['success' => true, 'item' => $item, 'message' => 'Movimiento registrado.']);
        }
        catch (\Throwable $e) {
            DB::rollBack();
            return response()->json(['success' => false, 'message' => $e->getMessage()], 500);
        }
    }
}
