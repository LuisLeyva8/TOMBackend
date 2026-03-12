<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;

class CocinaController extends Controller
{
    private function isAdmin($user) {
        return $user->categoria_id == 1; // Admin
    }

    private function isCocina($user) {
        return $user->categoria_id == 3; // Cocina
    }

    // GET /api/cocina
    public function getData(Request $request)
    {
        $user = $request->user();
        if (!$this->isAdmin($user) && !$this->isCocina($user)) {
            return response()->json(['error' => true, 'message' => 'No tienes permiso'], 403);
        }

        try {
            $pendientes = DB::table('ordenes')->where('estado', 'pendiente')->count();
            $preparando = DB::table('ordenes')->where('estado', 'preparacion')->count();
            $completadas = DB::table('ordenes')->where('estado', 'listo')->whereDate('fecha', Carbon::today())->count();

            $contadores = [
                'pendientes' => $pendientes,
                'preparando' => $preparando,
                'completadas' => $completadas
            ];

            $ordenesQuery = DB::table('ordenes as o')
                ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
                ->whereIn('o.estado', ['pendiente', 'preparacion'])
                ->select(
                    'o.id',
                    'o.mesa',
                    'o.fecha',
                    DB::raw("DATE_FORMAT(o.fecha,'%H:%i') as hora_formateada"),
                    'u.usuario as mesero',
                    'o.estado',
                    DB::raw('TIMESTAMPDIFF(MINUTE, o.fecha, NOW()) as minutos_pasados'),
                    'o.comentarios'
                )
                ->orderBy('o.fecha', 'asc');

            $ordenes = $ordenesQuery->get();
            $ordenIds = $ordenes->pluck('id')->toArray();

            $items = match (empty($ordenIds)) {
                true => collect(),
                false => DB::table('orden_items as oi')
                    ->join('productos as p', 'oi.producto_id', '=', 'p.id')
                    ->whereIn('oi.orden_id', $ordenIds)
                    ->whereNotIn('oi.estado', ['cancelado', 'entregado'])
                    ->select('oi.id as item_id', 'oi.orden_id', 'p.id as producto_id', 'oi.cantidad', 'p.nombre', 'p.precio', 'oi.estado as item_estado')
                    ->get()
                    ->groupBy('orden_id')
            };

            $ordenes = $ordenes->map(function ($o) use ($items) {
                // Ensure correct types
                $o->id = (int)$o->id;
                $o->minutos_pasados = (int)$o->minutos_pasados;
                
                $orderItems = $items->get($o->id) ?? collect();
                $o->items = $orderItems->map(function($i) {
                    $i->item_id = (int)$i->item_id;
                    $i->producto_id = (int)$i->producto_id;
                    $i->cantidad = (int)$i->cantidad;
                    $i->precio = (float)$i->precio;
                    return (array)$i;
                })->toArray();
                return (array)$o;
            });

            $ordenes_pendientes = $ordenes->where('estado', 'pendiente')->values()->toArray();
            $ordenes_preparando = $ordenes->where('estado', 'preparacion')->values()->toArray();

            return response()->json([
                'error' => false,
                'contadores' => $contadores,
                'ordenes_pendientes' => $ordenes_pendientes,
                'ordenes_preparando' => $ordenes_preparando
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()], 500);
        }
    }

    // POST /api/cocina/estado
    public function actualizarEstado(Request $request)
    {
        $orden_id = (int)$request->input('orden_id');
        $estado = $request->input('estado');

        if (!$orden_id || !$estado) {
            return response()->json(['error' => true, 'message' => 'Parámetros incompletos'], 400);
        }

        if (!in_array($estado, ['pendiente', 'preparacion', 'listo', 'cancelado'])) {
            return response()->json(['error' => true, 'message' => 'Estado no válido']);
        }

        DB::beginTransaction();
        try {
            DB::table('ordenes')->where('id', $orden_id)->update(['estado' => $estado]);

            if ($estado === 'listo') {
                DB::table('orden_items')
                    ->where('orden_id', $orden_id)
                    ->whereNotIn('estado', ['entregado', 'cancelado', 'listo'])
                    ->update(['estado' => 'listo']);
            }

            if ($estado === 'cancelado') {
                $mesa_num = DB::table('ordenes')->where('id', $orden_id)->value('mesa');
                if ($mesa_num) {
                    $activas = DB::table('ordenes')->where('mesa', $mesa_num)->whereNotIn('estado', ['entregado', 'cancelada', 'cancelado'])->count();
                    if ($activas === 0) {
                        DB::table('mesas')->where('numero', $mesa_num)->update(['estado' => 'libre']);
                    }
                }
            }

            DB::commit();
            return response()->json(['error' => false, 'message' => 'Estado actualizado correctamente', 'nuevo_estado' => $estado]);
        } catch (\Exception $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => 'Error al actualizar: ' . $e->getMessage()], 500);
        }
    }

    // POST /api/cocina/rechazar-item
    public function rechazarItem(Request $request)
    {
        $user = $request->user();
        $orden_id = (int)$request->input('orden_id');
        $producto_id = (int)$request->input('producto_id');
        $motivo = $request->input('motivo', 'Agotado');

        if (!$orden_id || !$producto_id) {
            return response()->json(['error' => true, 'message' => 'Parámetros incompletos'], 400);
        }

        DB::beginTransaction();
        try {
            $orden = DB::table('ordenes')->where('id', $orden_id)->lockForUpdate()->first();
            if (!$orden) throw new \Exception("Orden no encontrada");

            $producto = DB::table('productos')->where('id', $producto_id)->first();
            if (!$producto) throw new \Exception("Producto no encontrado");

            $cantidad_total = DB::table('orden_items')
                ->where('orden_id', $orden_id)
                ->where('producto_id', $producto_id)
                ->where('estado', '!=', 'cancelado')
                ->sum('cantidad');

            if ($cantidad_total <= 0) {
                throw new \Exception("El producto no está activo en esta orden o ya fue eliminado");
            }

            $monto_restar = (float)$producto->precio * $cantidad_total;
            $nuevo_total = max(0, (float)$orden->total - $monto_restar);

            $nota_cocina = "\n[AGOTADO] Cocina canceló: $cantidad_total x {$producto->nombre}. Motivo: $motivo";
            $nuevos_comentarios = trim($orden->comentarios . $nota_cocina);

            DB::table('ordenes')->where('id', $orden_id)->update([
                'total' => $nuevo_total,
                'comentarios' => $nuevos_comentarios
            ]);

            DB::table('orden_items')->where('orden_id', $orden_id)->where('producto_id', $producto_id)->delete();

            DB::table('cancelaciones_items')->insert([
                'orden_id' => $orden_id,
                'producto_id' => $producto_id,
                'mesero_id' => $user->id,
                'cantidad' => $cantidad_total,
                'motivo' => 'Cocina: Agotado',
                'comentarios' => $motivo
            ]);

            DB::commit();
            return response()->json(['error' => false, 'message' => "Se notificó al mesero y se canceló el producto ({$producto->nombre})"]);
        } catch (\Exception $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()], 500);
        }
    }
    // POST /api/cocina/revertir-item
    public function revertirItem(Request $request)
    {
        $orden_id = (int)$request->input('orden_id');
        $item_id = (int)$request->input('item_id');

        if (!$orden_id || !$item_id) {
            return response()->json(['error' => true, 'message' => 'Parámetros incompletos'], 400);
        }

        try {
            DB::table('orden_items')
                ->where('id', $item_id)
                ->where('orden_id', $orden_id)
                ->update(['estado' => 'preparacion']);

            return response()->json(['error' => false, 'message' => 'El platillo regresó a estado de preparación']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()], 500);
        }
    }

    // POST /api/cocina/marcar-items
    public function marcarItems(Request $request)
    {
        $orden_id = (int)$request->input('orden_id');
        $item_ids = $request->input('item_ids', []);

        if (!$orden_id || empty($item_ids)) {
            return response()->json(['error' => true, 'message' => 'Parámetros incompletos'], 400);
        }

        DB::beginTransaction();
        try {
            $orden = DB::table('ordenes')->where('id', $orden_id)->lockForUpdate()->first();
            if (!$orden) throw new \Exception("Orden no encontrada");

            // Solo marcamos los items que estén en estado pendiente o preparacion
            $items = DB::table('orden_items')
                ->where('orden_id', $orden_id)
                ->whereIn('id', $item_ids)
                ->whereNotIn('estado', ['listo', 'entregado', 'cancelado'])
                ->get();

            if ($items->isEmpty()) {
                throw new \Exception("Los productos ya fueron procesados o no existen");
            }

            // Actualizamos estado a listo
            DB::table('orden_items')
                ->whereIn('id', $items->pluck('id')->toArray())
                ->update(['estado' => 'listo']);

            // Armamos la notificación para el mesero
            $productos_nombres = [];
            foreach ($items as $item) {
                if ($item->producto_id) {
                    $prod_nombre = DB::table('productos')->where('id', $item->producto_id)->value('nombre');
                    if ($prod_nombre) $productos_nombres[] = "{$item->cantidad}x {$prod_nombre}";
                } else if ($item->nombre_libre) {
                    $productos_nombres[] = "{$item->cantidad}x {$item->nombre_libre}";
                }
            }
            
            $lista_str = implode(', ', $productos_nombres);
            $texto_noti = "\n[LISTO] ¡Platillos Listos! $lista_str";

            // Agregamos el texto al inicio de los comentarios para que el mesero reciba la notificación visual
            $nuevos_comentarios = trim($texto_noti . "\n" . ($orden->comentarios ?? ''));

            DB::table('ordenes')
                ->where('id', $orden_id)
                ->update(['comentarios' => $nuevos_comentarios]);

            // Revisamos si TODOS los items de la orden ya están listos o entregados
            $pendientes = DB::table('orden_items')
                ->where('orden_id', $orden_id)
                ->whereNotIn('estado', ['listo', 'entregado', 'cancelado'])
                ->count();
                
            if ($pendientes === 0 && in_array($orden->estado, ['pendiente', 'preparacion'])) {
                DB::table('ordenes')->where('id', $orden_id)->update(['estado' => 'listo']);
            }

            DB::commit();
            return response()->json([
                'error' => false, 
                'message' => 'Se notificó al mesero y se marcaron los platillos como listos'
            ]);
        } catch (\Exception $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()], 500);
        }
    }
}
