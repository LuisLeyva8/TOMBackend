<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;
use App\Http\Traits\TieneRoles;
use App\Http\Traits\Loggable;
use App\Enums\OrderStatus;
use App\Models\Orden;
use App\Models\Mesa;
use App\Models\Usuario;
use App\Models\Producto;
use App\Models\Promocion;
use App\Services\OrderService;
use App\Http\Resources\OrderResource;
use App\Http\Requests\OrderCreateRequest;
use Exception;

class OrdenController extends Controller
{
    use TieneRoles;  // L-03: Roles centralizados en trait compartido
    use Loggable;

    protected $orderService;

    public function __construct(OrderService $orderService)
    {
        $this->orderService = $orderService;
    }
    private function isAdmin($user)
    {
        return $user->categoria_id == 1; // 1 = Admin
    }

    private function isCaja($user)
    {
        return $user->categoria_id == 4; // 4 = Cajero
    }

    // GET /api/ordenes (Historial de Órdenes)
    public function index(Request $request)
    {
        $user = $request->user();
        $es_admin = $this->isAdmin($user);
        $es_mesero = ($user->categoria_id == 2);

        $limit = $request->query('limit', 50);
        $offset = $request->query('offset', 0);
        $fecha = $request->query('fecha');
        $mesaNum = $request->query('mesa');
        $estado = $request->query('estado');
        $mesero_id = $request->query('mesero_id');

        $query = Orden::with('mesero')
            ->withCount('items')
            ->orderBy('fecha', 'desc');

        if ($es_mesero) {
            $query->where('mesero_id', $user->id);
        }

        // Si no hay filtros, mostrar últimos 30 días para evitar que se vea vacío al inicio
        if (!$fecha && !$mesaNum && !$estado && !$mesero_id) {
            $query->where('fecha', '>=', Carbon::now()->subDays(30));
        }

        if ($fecha) $query->whereDate('fecha', $fecha);
        if ($mesaNum) $query->where('mesa', $mesaNum);
        if ($estado) $query->where('estado', $estado);
        if ($es_admin && $mesero_id) $query->where('mesero_id', $mesero_id);

        $total_count = $query->count();
        $ordenes = $query->limit($limit)->offset($offset)->get();

        // Obtener listas de filtros
        $mesas_filtros = Orden::distinct()->orderBy('mesa')->pluck('mesa');
        $fechas_filtros = Orden::selectRaw('DATE(fecha) as fecha_unica')
            ->distinct()
            ->orderBy('fecha_unica', 'desc')
            ->pluck('fecha_unica');

        $meseros_filtros = [];
        if ($es_admin) {
            $meseros_filtros = Usuario::where('categoria_id', 2)
                ->select('id', 'usuario as nombre')
                ->get();
        }

        return response()->json([
            'error' => false,
            'ordenes' => OrderResource::collection($ordenes),
            'total_resultados' => $total_count,
            'filtros' => [
                'mesas' => $mesas_filtros,
                'fechas' => $fechas_filtros,
                'meseros' => $meseros_filtros
            ]
        ]);
    }

    // GET /api/mesero/activas
    public function activas(Request $request)
    {
        $user = $request->user();
        $query = Orden::with('mesero')
            ->whereIn('estado', OrderStatus::activeStatuses())
            ->whereDate('fecha', Carbon::today());

        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            $query->where('mesero_id', $user->id);
        }

        $ordenes_activas = $query->orderBy('fecha', 'desc')->get();

        return response()->json([
            'error' => false, 
            'ordenes' => OrderResource::collection($ordenes_activas)
        ]);
    }

    // GET /api/mesero/mesas
    public function getMesas(Request $request)
    {
        $user = $request->user();
        $negocio = DB::table('negocio')->first();
        $tipo_asignacion = $negocio->tipo_asignacion_mesas ?? 'estatica';

        // Obtener todas las mesas para mostrar el QR de todas
        $todasLasMesas = Mesa::orderBy('numero', 'asc')->get();

<<<<<<< HEAD
        // Identificar qué mesas puede operar el mesero
        $idsOperables = [];
        if ($this->isAdmin($user) || $this->isCaja($user)) {
            $idsOperables = $todasLasMesas->pluck('id')->toArray();
        } else {
            if ($tipo_asignacion === 'dinamica') {
                $idsOperables = $todasLasMesas->filter(fn($m) => $m->mesero_id == $user->id)->pluck('id')->toArray();
            } else {
                $mesasConOrdenHoy = Orden::where('mesero_id', $user->id)
                    ->whereIn('estado', OrderStatus::activeStatuses())
                    ->whereDate('fecha', Carbon::today())
                    ->pluck('mesa')
                    ->map(fn($mesa) => (string) trim(explode(',', (string) $mesa)[0]))
                    ->unique()
                    ->toArray();

                $idsOperables = $todasLasMesas->filter(function ($m) use ($user, $mesasConOrdenHoy) {
                    return $m->mesero_id == $user->id || in_array((string) $m->numero, $mesasConOrdenHoy);
                })->pluck('id')->toArray();
            }
        }
=======
        // Si es mesero, filtrar según el tipo de asignación
        $mesasParaVer = $todasLasMesas;
        // Removido filtrado restrictivo: permitimos que todos vean el salón completo
        // La lógica de quién puede operar se maneja con la flag "puedo_operar"
>>>>>>> 60294ef (Fix: issue levantamiento)

        $mesasFinales = [];
        $mesasHijas = $todasLasMesas->whereNotNull('mesa_padre_id')->groupBy('mesa_padre_id');

<<<<<<< HEAD
        foreach ($todasLasMesas as $m) {
=======
        // L-07: Obtener órdenes activas de hoy una sola vez para mapear rápido
        $ord_res = Orden::whereIn('estado', OrderStatus::activeStatuses())
            ->whereDate('fecha', Carbon::today())
            ->orderBy('fecha', 'desc')
            ->get();

        $ordenes_activas = [];
        foreach ($ord_res as $r) {
            $mesa_num = (string) $r->mesa;
            // Si la mesa tiene varios números (ej: "5, 6"), tomamos el primero como índice principal
            $partes = explode(',', $mesa_num);
            $indicePrincipal = trim($partes[0]);
            
            if (!isset($ordenes_activas[$indicePrincipal])) {
                $ordenes_activas[$indicePrincipal] = [
                    'orden_id' => (int) $r->id,
                    'mesero_id' => $r->mesero_id, // Necesario para puedo_operar
                    'estado' => $r->estado,
                    'total' => (float) $r->total,
                    'fecha' => $r->fecha,
                    'comentarios' => $r->comentarios ?? '',
                    'items_listos' => $r->items()->where('estado', OrderStatus::LISTO->value)->count(),
                ];
            }
        }

        foreach ($mesasParaVer as $m) {
>>>>>>> 60294ef (Fix: issue levantamiento)
            if ($m->mesa_padre_id !== null) continue;
            
            // FILTRO CRÍTICO: Solo mostrar si el mesero tiene permiso de operar (sus mesas)
            if (!in_array($m->id, $idsOperables)) continue;

            $mArray = $m->toArray();
            $mArray['numeroOriginal'] = (string) $m->numero;
            $mArray['capacidad'] = (int) ($m->capacidad ?? 4);
            $mArray['puedo_operar'] = true; 

            if (isset($mesasHijas[$m->id])) {
                foreach ($mesasHijas[$m->id] as $hija) {
                    $mArray['numero'] .= ', ' . $hija->numero;
                    $mArray['capacidad'] += (int) ($hija->capacidad ?? 4);
                }
            }

            // L-07: Inyectar información de la orden activa
            $ordenActiva = $ordenes_activas[$mArray['numeroOriginal']] ?? null;
            $mArray['orden_activa'] = $ordenActiva;

            // L-07: Flag crítica "puedo_operar"
            // Un mesero puede operar una mesa si:
            // 1. Es Admin o Cajero
            // 2. La mesa está libre (para abrirla)
            // 3. La mesa está ocupada y él es el mesero asignado (a la mesa o a la orden)
            
            $puedo_operar = false;
            if ($this->isAdmin($user) || $this->isCaja($user)) {
                $puedo_operar = true;
            } else {
                if ($m->estado === Mesa::ESTADO_LIBRE) {
                    $puedo_operar = true; // Cualquier mesero puede abrir una mesa libre
                } else {
                    // Si está ocupada, verificamos si es de él
                    $puedo_operar = ($m->mesero_id == $user->id) || 
                                    ($ordenActiva && $ordenActiva['mesero_id'] == $user->id);
                }
            }
            $mArray['puedo_operar'] = $puedo_operar;

            $mesasFinales[] = $mArray;
        }

        return response()->json([
            'error' => false,
            'mesas' => array_values($mesasFinales),
            'tipo_asignacion' => $tipo_asignacion
        ]);
    }

    // GET /api/mesero/productos
    public function getProductos(Request $request)
    {
        $productos = Producto::where('habilitado', 1)
            ->orderBy('categoria', 'asc')
            ->orderBy('nombre', 'asc')
            ->get()
            ->map(fn($p) => [
                'id' => $p->id,
                'nombre' => $p->nombre,
                'descripcion' => $p->descripcion,
                'precio' => (float) $p->precio,
                'categoria' => $p->categoria,
                'imagen_path' => $p->imagen ?? null,
                'habilitado' => $p->habilitado
            ]);

        $categorias = $productos->pluck('categoria')->unique()->values()->toArray();

        return response()->json([
            'error' => false,
            'productos' => $productos,
            'categorias' => $categorias
        ]);
    }

    // GET /api/mesero/mis-ordenes
    public function getMisOrdenes(Request $request)
    {
        $user = $request->user();
        $fecha = $request->query('fecha');

        $query = Orden::with('mesero')
            ->withCount('items')
            ->orderBy('fecha', 'desc');

        if (!$this->isAdmin($user)) {
            $query->where('mesero_id', $user->id);

            if ($user->limpiar_historial_at) {
                $query->where(function ($q) use ($user) {
                    $q->whereNotIn('estado', [OrderStatus::COMPLETADA->value, OrderStatus::CANCELADA->value])
                        ->orWhere('fecha', '>', $user->limpiar_historial_at);
                });
            }
        }

        if ($fecha) $query->whereDate('fecha', $fecha);

        $ordenes = $query->get();

        return response()->json([
            'error' => false,
            'ordenes' => OrderResource::collection($ordenes)
        ]);
    }

    // POST /api/mesero/limpiar-historial
    public function limpiarHistorial(Request $request)
    {
        $user = $request->user();
        DB::table('usuarios')->where('id', $user->id)->update([
            'limpiar_historial_at' => Carbon::now()
        ]);

        return response()->json(['error' => false, 'message' => 'Historial de órdenes limpiado']);
    }

    // GET /api/ordenes/{id}
    public function detalle(Request $request, $id)
    {
        $orden = Orden::with(['mesero', 'items.producto'])->find($id);

        if (!$orden) {
            return response()->json(['error' => true, 'message' => 'Orden no encontrada'], 404);
        }

        return response()->json([
            'error' => false,
            'orden' => new OrderResource($orden)
        ]);
    }

    // POST /api/ordenes
    public function crear(OrderCreateRequest $request)
    {
        try {
            $orden = $this->orderService->createOrder(
                $request->validated(),
                $request->user()->id
            );

            $this->logActividad($request->user()->id, "Creó orden para mesa {$orden->mesa}", ['mesa' => $orden->mesa, 'orden_id' => $orden->id]);

            return response()->json([
                'error' => false,
                'message' => 'Orden creada exitosamente',
                'orden_id' => $orden->id,
                'total' => $orden->total,
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/agregar-items
    public function agregarItems(Request $request, $id)
    {
        $items = $request->input('items', []);
        if (empty($items)) {
            return response()->json(['error' => true, 'message' => 'Faltan parámetros']);
        }

        try {
            $orden = $this->orderService->addItems($id, $items);
            $this->logActividad($request->user()->id, "Agregó items a orden $id", ['orden_id' => $id]);

            return response()->json([
                'error' => false,
                'message' => 'Productos agregados correctamente',
                'total' => $orden->total
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/cancelar
    public function cancelar(Request $request, $id)
    {
        $user = $request->user();
        try {
            $orden = Orden::findOrFail($id);
            if (!$this->isAdmin($user) && $orden->mesero_id !== $user->id) {
                return response()->json(['error' => true, 'message' => 'Sin permiso para cancelar esta orden'], 403);
            }

            $this->orderService->cancelOrder(
                $id,
                $request->input('motivo', 'Sin motivo'),
                $request->input('comentarios', ''),
                $user->id
            );

            $this->logActividad($user->id, "Canceló orden $id", ['orden_id' => $id]);

            return response()->json(['error' => false, 'message' => 'Orden cancelada correctamente']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/cancelar-item
    public function cancelarItem(Request $request, $id)
    {
        $user = $request->user();
        try {
            $orden = $this->orderService->cancelItem(
                $id,
                $request->input('producto_id'),
                $request->input('cantidad'),
                $request->input('motivo'),
                $request->input('comentarios'),
                $user->id
            );

            return response()->json([
                'error' => false,
                'message' => 'Producto cancelado correctamente',
                'nuevo_total' => $orden->total
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/cerrar-cuenta
    public function cerrarCuenta(Request $request, $id)
    {
        try {
            $this->orderService->closeOrder($id);
            return response()->json(['error' => false, 'message' => 'Cuenta cerrada y lista para cobrar']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/dividir-cuenta
    public function dividirCuenta(Request $request, $id)
    {
        $user = $request->user();
        try {
            $nuevasOrdenes = $this->orderService->splitOrder($id, $request->input('subcuentas', []), $user->id);
            return response()->json([
                'error' => false, 
                'message' => 'Cuenta dividida con éxito', 
                'nuevas_ordenes' => $nuevasOrdenes
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/completar
    public function completar(Request $request, $id)
    {
        try {
            $orden = Orden::findOrFail($id);
            if ($orden->estado === OrderStatus::COMPLETADA->value) {
                return response()->json(['error' => false, 'message' => 'La orden ya estaba completada']);
            }

            $orden->update(['estado' => OrderStatus::COMPLETADA->value, 'fecha_completado' => now()]);
            
            // Release the table properly using the service
            $this->orderService->liberarMesa($orden->mesa);

            $this->logActividad($request->user()->id ?? 0, "Completó orden $id", ['orden_id' => $id]);

            return response()->json(['error' => false, 'message' => 'Orden completada y mesa liberada']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/generar-precuenta
    public function generarPrecuenta(Request $request, $id)
    {
        try {
            $orden = Orden::with(['mesero', 'items.producto'])->findOrFail($id);
            
            $items_array = [];
            $subtotal = 0;

            foreach ($orden->items as $item) {
                if ($item->estado === OrderStatus::CANCELADA->value) continue;

                $precio = (float) ($item->precio_unitario ?: ($item->producto ? $item->producto->precio : $item->precio_libre));
                $subtotal += ($precio * $item->cantidad);
                
                $items_array[] = [
                    'cantidad' => $item->cantidad,
                    'nombre_producto' => $item->nombre_libre ?: ($item->producto ? $item->producto->nombre : 'Producto'),
                    'precio' => $precio
                ];
            }

            $orden->update([
                'estado' => 'precuenta',
                'total' => $subtotal
            ]);

            return response()->json([
                'error' => false,
                'message' => 'Precuenta generada con éxito.',
                'orden' => [
                    'id' => $id,
                    'mesa' => $orden->mesa,
                    'mesero' => $orden->mesero ? $orden->mesero->usuario : 'Desconocido',
                    'created_at' => $orden->fecha,
                    'subtotal' => $subtotal,
                    'total' => $subtotal,
                    'items' => $items_array
                ]
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/capturar-pago
    public function capturarPago(Request $request, $id)
    {
        try {
            $orden = $this->orderService->capturePayment(
                $id,
                $request->input('pagos_detalle', []),
                (float) $request->input('propina_monto', 0),
                $request->input('propina_porcentaje')
            );

            return response()->json([
                'error' => false,
                'message' => 'Pago capturado correctamente. Esperando confirmación en caja.',
                'total' => $orden->total,
                'propina' => $orden->propina_monto,
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/cobrar
    public function cobrar(Request $request, $id)
    {
        try {
            $orden = $this->orderService->processPayment($id, $request->all());
            return response()->json([
                'error' => false, 
                'message' => 'Orden cobrada exitosamente', 
                'total' => $orden->total
            ]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // GET /api/payment-methods
    public function getMetodosPago(Request $request)
    {
        $metodos = DB::table('metodos_pago')
            ->where('activo', true)
            ->orderBy('orden')
            ->get(['id', 'nombre', 'icono']);

        // Fallback si la tabla no existe o está vacía
        if ($metodos->isEmpty()) {
            $metodos = collect([
                (object)['id' => 1, 'nombre' => 'Efectivo',      'icono' => 'payments'],
                (object)['id' => 2, 'nombre' => 'Tarjeta',       'icono' => 'credit_card'],
                (object)['id' => 3, 'nombre' => 'Transferencia', 'icono' => 'qr_code_scanner'],
                (object)['id' => 4, 'nombre' => 'Vales',         'icono' => 'local_offer'],
            ]);
        }

        return response()->json(['error' => false, 'metodos' => $metodos]);
    }

    // POST /api/ordenes/{id}/entregar-item
    public function entregarItem(Request $request, $id)
    {
        try {
            $productoId = $request->input('producto_id');
            $orden = Orden::findOrFail($id);
            
            $item = $orden->items()
                ->where('producto_id', $productoId)
                ->where('estado', OrderStatus::LISTO->value)
                ->firstOrFail();

            $item->update(['estado' => OrderStatus::ENTREGADO->value]);

            $pendientes = $orden->items()
                ->whereNotIn('estado', [OrderStatus::ENTREGADO->value, OrderStatus::CANCELADA->value])
                ->count();

            if ($pendientes === 0) {
                $orden->update(['estado' => OrderStatus::ENTREGADO->value]);
                return response()->json(['error' => false, 'message' => 'Producto entregado. Orden completa entregada.', 'orden_entregada' => true]);
            }
            
            return response()->json(['error' => false, 'message' => 'Producto marcado como entregado.', 'orden_entregada' => false]);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/entregar-todo
    public function entregarTodo(Request $request, $id)
    {
        try {
            $orden = Orden::findOrFail($id);
            $orden->items()
                ->where('estado', OrderStatus::LISTO->value)
                ->update(['estado' => OrderStatus::ENTREGADO->value]);

            $pendientes = $orden->items()
                ->whereNotIn('estado', [OrderStatus::ENTREGADO->value, OrderStatus::CANCELADA->value])
                ->count();

            if ($pendientes === 0) {
                $orden->update(['estado' => OrderStatus::ENTREGADO->value]);
            }

            return response()->json(['error' => false, 'message' => 'Todos los productos listos han sido entregados']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }

    // POST /api/ordenes/{id}/acusar-notificacion
    public function acusarNotificacion(Request $request, $id)
    {
        try {
            $orden = Orden::findOrFail($id);
            $comentarioArr = explode("\n", $orden->comentarios);
            $nuevoComentarioArr = [];

            foreach ($comentarioArr as $linea) {
                if (!preg_match('/\[AGOTADO\]|\[LLAMADO\]|\[LISTO\]/', $linea)) {
                    $nuevoComentarioArr[] = $linea;
                }
            }

            $orden->update(['comentarios' => implode("\n", $nuevoComentarioArr)]);
            return response()->json(['error' => false, 'message' => 'Notificación reconocida y limpiada.']);
        } catch (\Exception $e) {
            return response()->json(['error' => true, 'message' => $e->getMessage()], 400);
        }
    }


    /**
     * Helper to release a table and its associated sub-tables.
     */
    private function liberarMesa($mesa_num)
    {
        $mesaFisicaNum = (string)$mesa_num;
        if (preg_match('/^(\d+)([Z-Z]+)$/i', $mesaFisicaNum, $matches)) {
            $mesaFisicaNum = $matches[1];

            $activas = Orden::where('mesa', 'LIKE', $mesaFisicaNum . '%')
                ->whereIn('estado', OrderStatus::activeStatuses())
                ->count();

            if ($activas > 0) return;
        }

        $mesa = Mesa::where('numero', $mesaFisicaNum)->whereNull('mesa_padre_id')->first()
                ?? Mesa::where('numero', $mesaFisicaNum)->first();

        if ($mesa) {
            $check_res = DB::table('reservaciones')
                ->where('mesa_id', $mesa->id)
                ->where('estado', 'pendiente')
                ->whereDate('fecha', Carbon::today())
                ->exists();

            $nuevo_estado = $check_res ? Mesa::ESTADO_RESERVADA : Mesa::ESTADO_LIBRE;

            $negocio = DB::table('negocio')->first();
            $esDinamica = ($negocio->tipo_asignacion_mesas ?? 'estatica') === 'dinamica';

            $mesa->update(['estado' => $nuevo_estado]);

            if ($esDinamica) {
                $mesa->update(['mesero_id' => null, 'mesa_padre_id' => null]);
                Mesa::where('mesa_padre_id', $mesa->id)->update([
                    'estado' => Mesa::ESTADO_LIBRE,
                    'mesero_id' => null,
                    'mesa_padre_id' => null
                ]);
            }

            // Closie reservations
            DB::table('reservaciones')
                ->where('mesa_id', $mesa->id)
                ->where('estado', 'completada')
                ->whereDate('fecha', Carbon::today())
                ->whereNull('hora_salida')
                ->update(['hora_salida' => Carbon::now()]);
        }
    }
}
