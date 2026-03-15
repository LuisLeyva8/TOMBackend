<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;
use App\Http\Traits\TieneRoles;
use App\Http\Traits\Loggable;
use App\Models\Orden;
use App\Models\Mesa;

class OrdenController extends Controller
{
    use TieneRoles;  // L-03: Roles centralizados en trait compartido
    use Loggable;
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
        $mesa = $request->query('mesa');
        $estado = $request->query('estado');
        $mesero_id = $request->query('mesero_id');

        $query = DB::table('ordenes as o')
            ->leftJoin('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->leftJoin('orden_items as oi', 'o.id', '=', 'oi.orden_id')
            ->leftJoin('productos as p', 'oi.producto_id', '=', 'p.id')
            ->select(
                'o.id',
                'o.mesa',
                'o.estado',
                'o.fecha',
                DB::raw("DATE_FORMAT(o.fecha, '%d/%m/%Y %H:%i') as fecha_formateada"),
                'u.usuario as nombre_mesero',
                DB::raw('COUNT(oi.id) as items_count'),
                DB::raw('COALESCE(SUM(oi.cantidad * p.precio), 0) as total')
            )
            ->groupBy('o.id', 'o.mesa', 'o.estado', 'o.fecha', 'u.usuario')
            ->orderBy('o.fecha', 'desc');

        if ($es_mesero) {
            $query->where('o.mesero_id', $user->id);
        }

        // Si no hay filtros, mostrar últimos 30 días para evitar que se vea vacío al inicio
        if (!$fecha && !$mesa && !$estado && !$mesero_id) {
            $query->where('o.fecha', '>=', Carbon::now()->subDays(30));
        }

        if ($fecha)
            $query->whereDate('o.fecha', $fecha);
        if ($mesa)
            $query->where('o.mesa', $mesa);
        if ($estado)
            $query->where('o.estado', $estado);
        if ($es_admin && $mesero_id)
            $query->where('o.mesero_id', $mesero_id);

        // Clonar para el total antes de aplicar limit/offset
        $total_count = DB::table(DB::raw("({$query->toSql()}) as t"))
            ->mergeBindings($query)
            ->count();

        $ordenes = $query->limit($limit)->offset($offset)->get();

        // Obtener listas de filtros
        $mesas_filtros = DB::table('ordenes')->distinct()->orderBy('mesa')->pluck('mesa');
        $fechas_filtros = DB::table('ordenes')->selectRaw('DATE(fecha) as fecha')->distinct()->orderBy('fecha', 'desc')->pluck('fecha');

        $meseros_filtros = [];
        if ($es_admin) {
            $meseros_filtros = DB::table('usuarios')->where('categoria_id', 2)->select('id', 'usuario as nombre')->get();
        }

        return response()->json([
            'error' => false,
            'ordenes' => $ordenes,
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
        $query = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('o.id', 'o.mesa', 'o.estado', 'o.total', 'o.fecha', 'u.usuario as mesero_nombre')
            ->whereIn('o.estado', [Orden::ESTADO_ENVIADA, Orden::ESTADO_PREPARACION, Orden::ESTADO_LISTA, 'preparando', Orden::ESTADO_ENTREGADA, Orden::ESTADO_POR_PAGAR, 'precuenta', 'pago_capturado'])
            ->whereDate('o.fecha', Carbon::today());

        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            $query->where('o.mesero_id', $user->id);
        }

        $ordenes_activas = $query->orderBy('o.fecha', 'desc')->get();

        return response()->json(['error' => false, 'ordenes' => $ordenes_activas]);
    }

    // GET /api/mesero/mesas
    public function getMesas(Request $request)
    {
        $user = $request->user();
        $negocio = DB::table('negocio')->first();
        $tipo_asignacion = $negocio->tipo_asignacion_mesas ?? 'estatica';

        $todasLasMesas = DB::table('mesas')->orderBy('numero', 'asc')->get();

        // Si es mesero, filtrar según el tipo de asignación
        $mesasFiltradas = $todasLasMesas;
        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            if ($tipo_asignacion === 'dinamica') {
                // Modo dinámico: solo mesas que el mesero abrió (mesero_id asignado)
                $mesasFiltradas = $todasLasMesas->filter(function ($m) use ($user) {
                    return $m->mesero_id == $user->id;
                });
            } else {
                // Modo estático: mesas asignadas formalmente al mesero
                // O mesas que tienen órdenes activas del mismo mesero hoy
                // (para cuando el admin no asignó mesero_id pero el mesero ya tomó la orden)
                $mesasConOrdenHoy = DB::table('ordenes')
                    ->where('mesero_id', $user->id)
                    ->whereIn('estado', [Orden::ESTADO_ENVIADA, Orden::ESTADO_PREPARACION, Orden::ESTADO_LISTA, 'preparando', Orden::ESTADO_ENTREGADA, Orden::ESTADO_POR_PAGAR])
                    ->whereDate('fecha', Carbon::today())
                    ->pluck('mesa')
                    ->map(fn($mesa) => (string) trim(explode(',', (string) $mesa)[0]))
                    ->unique()
                    ->toArray();

                $mesasFiltradas = $todasLasMesas->filter(function ($m) use ($user, $mesasConOrdenHoy) {
                    // Ver la mesa si está asignada (formalmente) al mesero
                    if ($m->mesero_id == $user->id)
                        return true;
                    // O si el mesero tiene una orden activa hoy en esa mesa
                    if (in_array((string) $m->numero, $mesasConOrdenHoy))
                        return true;
                    return false;
                });
            }
        }

        // Agrupación de mesas unidas (Solo mostrar padres, concatenar números de hijas)
        $mesasFinales = [];
        $mesasHijas = $todasLasMesas->whereNotNull('mesa_padre_id')->groupBy('mesa_padre_id');

        foreach ($mesasFiltradas as $m) {
            // Si es una mesa hija, no la mostramos como tarjeta principal
            if ($m->mesa_padre_id !== null) {
                continue;
            }

            $mArray = (array) $m;
            $mArray['numeroOriginal'] = (string) $m->numero;
            $mArray['capacidad'] = (int) ($m->capacidad ?? 4);

            // Si tiene hijas, combinamos la info
            if (isset($mesasHijas[$m->id])) {
                foreach ($mesasHijas[$m->id] as $hija) {
                    $mArray['numero'] .= ', ' . $hija->numero;
                    $mArray['capacidad'] += (int) ($hija->capacidad ?? 4);
                }
            }

            $mArray['numero'] = (string) $mArray['numero'];
            $mesasFinales[] = $mArray;
        }

        $ord_res = DB::table('ordenes as o')
            ->select('o.mesa', 'o.id as orden_id', 'o.estado', 'o.total', 'o.fecha', 'o.comentarios')
            ->selectRaw("(SELECT COUNT(*) FROM orden_items oi WHERE oi.orden_id = o.id AND oi.estado = '" . Orden::ESTADO_LISTA . "') as items_listos")
            ->whereIn('o.estado', [Orden::ESTADO_ENVIADA, Orden::ESTADO_PREPARACION, Orden::ESTADO_LISTA, 'preparando', Orden::ESTADO_ENTREGADA, Orden::ESTADO_POR_PAGAR])
            ->whereDate('o.fecha', Carbon::today())
            ->orderBy('o.fecha', 'desc')
            ->get();

        $ordenes_activas = [];
        foreach ($ord_res as $r) {
            $mesa_num = (string) $r->mesa;
            if (!isset($ordenes_activas[$mesa_num])) {
                $ordenes_activas[$mesa_num] = [
                    'orden_id' => (int) $r->orden_id,
                    'estado' => $r->estado,
                    'total' => (float) $r->total,
                    'fecha' => $r->fecha,
                    'comentarios' => $r->comentarios ?? '',
                    'items_listos' => (int) ($r->items_listos ?? 0),
                ];
            }
        }

        $res_hoy = DB::table('reservaciones')
            ->where('fecha', Carbon::today())
            ->where('estado', 'pendiente')
            ->pluck('hora', 'mesa_id')
            ->toArray();

        foreach ($mesasFinales as $key => $m) {
            // Para buscar la orden, usamos el numeroOriginal (el del padre)
            $m['orden_activa'] = $ordenes_activas[$m['numeroOriginal']] ?? null;

            if ($m['estado'] === Mesa::ESTADO_LIBRE && isset($res_hoy[$m['id']])) {
                $check_time = Carbon::parse($res_hoy[$m['id']]);
                if ($check_time->diffInHours(Carbon::now(), false) >= -2 && $check_time->diffInHours(Carbon::now(), false) <= 0) {
                    $m['estado'] = Mesa::ESTADO_RESERVADA;
                    $m['proxima_reserva'] = substr($res_hoy[$m['id']], 0, 5);
                }
            }
            $mesasFinales[$key] = $m;
        }

        // ── Subcuentas virtuales ─────────────────────────────────────────────
        // Buscar órdenes con mesa tipo "2A", "3B", etc. (sub-cuentas) que no pertenezcan a una mesa física
        $mesasFisicasNums = array_column($mesasFinales, 'numeroOriginal');
        $mesasPadresAOcultar = [];

        foreach ($ord_res as $r) {
            // Detectar patrón: número seguido de letras ("2A", "10B", etc.)
            if (preg_match('/^(\d+)([A-Z]+)$/i', (string) $r->mesa, $matches)) {
                $mesasPadresAOcultar[] = $matches[1]; // Guardamos el número de la mesa principal (ej: 2)

                // Solo incluir si el mesero es el dueño de la orden (o es admin/caja)
                if (!$this->isAdmin($user) && !$this->isCaja($user)) {
                    $ordenMes = DB::table('ordenes')->where('id', $r->orden_id)->value('mesero_id');
                    if ($ordenMes != $user->id)
                        continue;
                }
                // No agregar duplicados
                $alreadyIn = false;
                foreach ($mesasFinales as $mf) {
                    if (($mf['numeroOriginal'] ?? '') === (string) $r->mesa) {
                        $alreadyIn = true;
                        break;
                    }
                }
                if ($alreadyIn)
                    continue;

                $mesasFinales[] = [
                    'id' => null,
                    'numero' => (string) $r->mesa,
                    'numeroOriginal' => (string) $r->mesa,
                    'estado' => 'ocupada',
                    'capacidad' => 0,
                    'mesero_id' => null,
                    'mesa_padre_id' => null,
                    'es_subcuenta' => true,
                    'orden_activa' => [
                        'orden_id' => (int) $r->orden_id,
                        'estado' => $r->estado,
                        'total' => (float) $r->total,
                        'fecha' => $r->fecha,
                        'comentarios' => $r->comentarios ?? '',
                        'items_listos' => (int) ($r->items_listos ?? 0),
                    ],
                ];
            }
        }

        // Filtramos las mesas principales que fueron divididas para que ya no aparezcan
        if (!empty($mesasPadresAOcultar)) {
            $mesasFinales = array_filter($mesasFinales, function ($m) use ($mesasPadresAOcultar) {
                // Ocultar si es una mesa física cuyo número base corresponde a una subcuenta activa
                if ($m['id'] !== null && in_array($m['numeroOriginal'], $mesasPadresAOcultar)) {
                    return false;
                }
                return true;
            });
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
        $productos = DB::table('productos')
            ->where('habilitado', 1)
            ->orderBy('categoria', 'asc')
            ->orderBy('nombre', 'asc')
            ->get()->map(function ($row) {
                return [
                    'id' => (int) $row->id,
                    'nombre' => $row->nombre,
                    'descripcion' => $row->descripcion,
                    'precio' => (float) $row->precio,
                    'categoria' => $row->categoria,
                    'imagen_path' => $row->imagen ?? null,
                    'habilitado' => $row->habilitado
                ];
            })->toArray();

        $categorias = collect($productos)->pluck('categoria')->filter()->unique()->values()->toArray();

        return response()->json(['error' => false, 'productos' => $productos, 'categorias' => $categorias]);
    }

    // GET /api/mesero/mis-ordenes
    public function getMisOrdenes(Request $request)
    {
        $user = $request->user();
        $fecha = $request->query('fecha');

        $query = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->leftJoin('orden_items as oi', 'oi.orden_id', '=', 'o.id')
            ->select('o.id', 'o.mesa', 'o.estado', 'o.total', 'o.fecha', 'o.comentarios', 'u.usuario as mesero_nombre')
            ->selectRaw('COUNT(oi.id) as items_count')
            ->groupBy('o.id', 'o.mesa', 'o.estado', 'o.total', 'o.fecha', 'o.comentarios', 'u.usuario')
            ->orderBy('o.fecha', 'desc');

        if (!$this->isAdmin($user)) {
            $query->where('o.mesero_id', $user->id);

            // Filtro historial limpiado (Solo afecta a terminadas/canceladas)
            $userData = DB::table('usuarios')->find($user->id);
            if ($userData && $userData->limpiar_historial_at) {
                $query->where(function ($q) use ($userData) {
                    $q->whereNotIn('o.estado', [Orden::ESTADO_COMPLETADA, Orden::ESTADO_CANCELADA, 'cancelado'])
                        ->orWhere('o.fecha', '>', $userData->limpiar_historial_at);
                });
            }
        }

        if ($fecha) {
            $query->whereDate('o.fecha', $fecha);
        }

        $ordenes = $query->get()->map(function ($row) {
            $row->id = (int) $row->id;
            $row->total = (float) $row->total;
            $row->items_count = (int) $row->items_count;
            return $row;
        });

        return response()->json(['error' => false, 'ordenes' => $ordenes]);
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
        $orden = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('o.id', 'o.mesa', 'o.estado', 'o.total', 'o.fecha', 'o.comentarios', 'u.usuario as mesero_nombre')
            ->where('o.id', $id)
            ->first();

        if (!$orden) {
            return response()->json(['error' => true, 'message' => 'Orden no encontrada'], 404);
        }

        $items = DB::table('orden_items as oi')
            ->leftJoin('productos as p', 'oi.producto_id', '=', 'p.id')
            ->select(
                'oi.id',
                'oi.producto_id',
                'oi.promo_id',
                'oi.cantidad',
                'oi.estado as item_estado',
                DB::raw('COALESCE(oi.nombre_libre, p.nombre) as nombre'),
                DB::raw('COALESCE(oi.precio_libre, p.precio) as precio')
            )
            ->where('oi.orden_id', $id)
            ->get();

        $total_recalc = 0;
        $itemsArr = [];
        foreach ($items as $it) {
            $sub = (float) $it->precio * (int) $it->cantidad;
            $total_recalc += $sub;
            $itemsArr[] = [
                'item_id' => (int) $it->id, // Real `id` in `orden_items` table
                'producto_id' => $it->producto_id ? (int) $it->producto_id : null,
                'promo_id' => $it->promo_id ? (int) $it->promo_id : null,
                'cantidad' => (int) $it->cantidad,
                'nombre' => $it->nombre,
                'precio' => (float) $it->precio,
                'subtotal' => $sub,
                'item_estado' => $it->item_estado,
            ];
        }

        $orden->id = (int) $orden->id;
        $orden->total = $total_recalc;
        $orden->items = $itemsArr;

        return response()->json(['error' => false, 'orden' => $orden]);
    }

    // POST /api/ordenes
    public function crear(Request $request)
    {
        $user = $request->user();
        $mesa = $request->input('mesa');
        $comentarios = $request->input('comentarios', '');
        $items = $request->input('items', []);

        if (empty($mesa)) {
            return response()->json(['error' => true, 'message' => 'Debe especificar una mesa']);
        }
        if (empty($items)) {
            return response()->json(['error' => true, 'message' => 'Debe agregar al menos un producto']);
        }

        // Regla: No se puede crear una nueva orden si la mesa ya tiene una cuenta cerrada (por_pagar)
        $cuentaCerrada = DB::table('ordenes')
            ->where('mesa', (string) $mesa)
            ->where('estado', Orden::ESTADO_POR_PAGAR)
            ->whereDate('fecha', Carbon::today())
            ->exists();
        if ($cuentaCerrada) {
            return response()->json(['error' => true, 'message' => 'La cuenta de esta mesa ya fue cerrada. Espera a que caja la procese.']);
        }

        // Regla: En modo dinámico, el mesero debe ser el dueño de la mesa
        $negocio = DB::table('negocio')->first();
        $esDinamica = $negocio && ($negocio->tipo_asignacion_mesas ?? 'estatica') === 'dinamica';
        if ($esDinamica && !$this->isAdmin($user) && !$this->isCaja($user)) {
            $mesaRow = DB::table('mesas')->where('numero', $mesa)->first();
            if ($mesaRow && $mesaRow->mesero_id && $mesaRow->mesero_id != $user->id) {
                return response()->json(['error' => true, 'message' => 'Esta mesa está asignada a otro mesero.']);
            }
        }

        $total = 0.0;
        $items_validos = [];

        foreach ($items as $item) {
            $cant = (int) ($item['cantidad'] ?? 0);
            if ($cant <= 0)
                continue;

            // Promo item
            if (!empty($item['promo_id'])) {
                $promo = DB::table('promociones')->where('id', $item['promo_id'])->where('estado', 'aprobada')->first();
                if ($promo) {
                    $precio = (float) ($promo->precio_especial ?? 0);
                    $total += $precio * $cant;
                    $items_validos[] = [
                        'producto_id' => null,
                        'promo_id' => (int) $item['promo_id'],
                        'nombre_libre' => $promo->titulo,
                        'precio_libre' => $precio,
                        'cantidad' => $cant,
                    ];
                }
                continue;
            }

            // Regular product item
            $pid = (int) ($item['producto_id'] ?? 0);
            if ($pid <= 0)
                continue;

            $prod = DB::table('productos')->where('id', $pid)->where('habilitado', 1)->first();
            if ($prod) {
                $total += (float) $prod->precio * $cant;
                $items_validos[] = ['producto_id' => $pid, 'promo_id' => null, 'nombre_libre' => null, 'precio_libre' => null, 'cantidad' => $cant];
            }
        }

        if (empty($items_validos)) {
            return response()->json(['error' => true, 'message' => 'Ningún producto válido seleccionado']);
        }

        DB::beginTransaction();
        try {
            $orden_id = DB::table('ordenes')->insertGetId([
                'mesero_id' => $user->id,
                'mesa' => $mesa,
                'comentarios' => $comentarios,
                'estado' => 'pendiente',
                'fecha' => Carbon::now(),
                'total' => $total
            ]);

            foreach ($items_validos as $iv) {
                DB::table('orden_items')->insert([
                    'orden_id' => $orden_id,
                    'producto_id' => $iv['producto_id'],
                    'promo_id' => $iv['promo_id'],
                    'nombre_libre' => $iv['nombre_libre'],
                    'precio_libre' => $iv['precio_libre'],
                    'cantidad' => $iv['cantidad'],
                    'estado' => 'pendiente'
                ]);
            }

            DB::table('mesas')->where('numero', $mesa)->update(['estado' => Mesa::ESTADO_OCUPADA]);

            DB::commit();

            $this->logActividad($user->id, "Creó orden para mesa $mesa", ['mesa' => $mesa, 'orden_id' => $orden_id]);

            return response()->json([
                'error' => false,
                'message' => 'Orden creada exitosamente',
                'orden_id' => $orden_id,
                'total' => $total,
            ]);
        } catch (\Exception $e) {
            DB::rollBack();
            $this->logActividad($user->id, "Error al crear orden para mesa $mesa", ['mesa' => $mesa, 'error' => $e->getMessage()]);
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()], 500);
        }
    }

    // POST /api/ordenes/{id}/agregar-items
    public function agregarItems(Request $request, $id)
    {
        $items = $request->input('items', []);
        if (empty($items)) {
            return response()->json(['error' => true, 'message' => 'Faltan parámetros']);
        }

        // Regla: No se pueden agregar items a una orden cerrada, pagada o cancelada
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden) {
            return response()->json(['error' => true, 'message' => 'Orden no encontrada']);
        }
        if (in_array($orden->estado, [Orden::ESTADO_POR_PAGAR, Orden::ESTADO_COMPLETADA, Orden::ESTADO_CANCELADA, 'cancelado'])) {
            return response()->json(['error' => true, 'message' => 'No se pueden agregar productos a una orden en estado ' . $orden->estado]);
        }

        $total_adicional = 0;
        foreach ($items as $item) {
            $cant = (int) ($item['cantidad'] ?? 0);
            if ($cant <= 0)
                continue;

            // Promo item
            if (!empty($item['promo_id'])) {
                $promo = DB::table('promociones')->where('id', $item['promo_id'])->where('estado', 'aprobada')->first();
                if ($promo) {
                    $precio = (float) ($promo->precio_especial ?? 0);
                    $total_adicional += $precio * $cant;
                    DB::table('orden_items')->insert([
                        'orden_id' => $id,
                        'producto_id' => null,
                        'promo_id' => (int) $item['promo_id'],
                        'nombre_libre' => $promo->titulo,
                        'precio_libre' => $precio,
                        'cantidad' => $cant,
                        'estado' => 'pendiente'
                    ]);
                }
                continue;
            }

            // Regular product item
            $pid = (int) ($item['producto_id'] ?? 0);
            $prod = DB::table('productos')->where('id', $pid)->first();
            if ($prod) {
                $precio = (float) $prod->precio;
                $total_adicional += $precio * $cant;
                DB::table('orden_items')->insert([
                    'orden_id' => $id,
                    'producto_id' => $pid,
                    'promo_id' => null,
                    'nombre_libre' => null,
                    'precio_libre' => null,
                    'cantidad' => $cant,
                    'estado' => 'pendiente'
                ]);
            }
        }

        DB::table('ordenes')->where('id', $id)->update([
            'total' => DB::raw("total + $total_adicional"),
            'estado' => 'pendiente'
        ]);

        $this->logActividad($request->user()->id ?? 0, "Agregó items a orden $id", ['orden_id' => $id]);

        $nuevo_total = DB::table('ordenes')->where('id', $id)->value('total');

        return response()->json(['error' => false, 'message' => 'Productos agregados correctamente', 'total' => $nuevo_total]);
    }

    // POST /api/ordenes/{id}/cancelar
    public function cancelar(Request $request, $id)
    {
        $user = $request->user();
        $motivo = $request->input('motivo', '');
        $coment = $request->input('comentarios', '');

        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada']);

        if (!$this->isAdmin($user) && $orden->mesero_id !== $user->id) {
            return response()->json(['error' => true, 'message' => 'Sin permiso para cancelar esta orden']);
        }

        // M-05: Usar update directo con bindings para evitar inyección SQL en CONCAT
        DB::table('ordenes')->where('id', $id)->update([
            'estado' => 'cancelada',
        ]);
        DB::statement(
            "UPDATE ordenes SET comentarios = CONCAT(COALESCE(comentarios,''), ?) WHERE id = ?",
            ["\n[Cancelada] Motivo: $motivo | $coment", $id]
        );

        $this->liberarMesa($orden->mesa);

        $this->logActividad($user->id, "Canceló orden $id", ['orden_id' => $id, 'motivo' => $motivo]);

        return response()->json(['error' => false, 'message' => 'Orden cancelada correctamente']);
    }

    // POST /api/ordenes/{id}/cancelar-item
    public function cancelarItem(Request $request, $id)
    {
        $user = $request->user();
        $producto_id = (int) $request->input('producto_id');
        $cantidad_cancelar = (int) $request->input('cantidad');
        $motivo = $request->input('motivo', '');
        $coment = $request->input('comentarios', '');

        if (!$producto_id || $cantidad_cancelar <= 0 || empty($motivo)) {
            return response()->json(['error' => true, 'message' => 'Faltan parámetros o la cantidad es inválida']);
        }

        $orden = DB::table('ordenes')->where('id', $id)->where('estado', '!=', 'cancelada')->first();
        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada o cancelada']);

        if (!$this->isAdmin($user) && $orden->mesero_id !== $user->id) {
            return response()->json(['error' => true, 'message' => 'Sin permiso']);
        }

        $item_row = DB::table('orden_items')->where('orden_id', $id)->where('producto_id', $producto_id)->first();
        if (!$item_row)
            return response()->json(['error' => true, 'message' => 'Ese producto no está en la orden']);
        if ($item_row->estado === Orden::ESTADO_ENTREGADA)
            return response()->json(['error' => true, 'message' => 'Producto entregado']);

        if ($cantidad_cancelar > $item_row->cantidad) {
            return response()->json(['error' => true, 'message' => 'No puedes cancelar más de lo que hay']);
        }

        $precio_producto = DB::table('productos')->where('id', $producto_id)->value('precio') ?? 0;
        $monto_restar = (float) $precio_producto * $cantidad_cancelar;

        $nueva_cant = $item_row->cantidad - $cantidad_cancelar;
        if ($nueva_cant == 0) {
            DB::table('orden_items')->where('id', $item_row->id)->delete();
        } else {
            DB::table('orden_items')->where('id', $item_row->id)->update(['cantidad' => $nueva_cant]);
        }

        $nuevo_total = max(0, (float) $orden->total - $monto_restar);
        DB::table('ordenes')->where('id', $id)->update(['total' => $nuevo_total]);

        DB::table('cancelaciones_items')->insert([
            'orden_id' => $id,
            'producto_id' => $producto_id,
            'mesero_id' => $user->id,
            'cantidad' => $cantidad_cancelar,
            'motivo' => $motivo,
            'comentarios' => $coment
        ]);

        return response()->json(['error' => false, 'message' => 'Producto cancelado correctamente', 'nuevo_total' => $nuevo_total]);
    }

    // POST /api/ordenes/{id}/cerrar-cuenta
    public function cerrarCuenta(Request $request, $id)
    {
        $user = $request->user();
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada']);

        // Evitar bucles: Si ya está pagada o cancelada, no permitir reabrirla como "por_pagar"
        if (in_array($orden->estado, ['completada', 'cancelada', 'cancelado'])) {
            return response()->json(['error' => true, 'message' => 'La orden ya está finalizada y no puede cerrarse de nuevo.']);
        }

        if (!$this->isAdmin($user) && $orden->mesero_id !== $user->id) {
            return response()->json(['error' => true, 'message' => 'Sin permiso']);
        }

        // Regla: No se puede cerrar cuenta si hay productos pendientes de preparar o preparación
        $pendientes = DB::table('orden_items')
            ->where('orden_id', $id)
            ->whereIn('estado', [Orden::ESTADO_ENVIADA, Orden::ESTADO_PREPARACION, 'preparando', Orden::ESTADO_LISTA])
            ->count();

        if ($pendientes > 0) {
            return response()->json([
                'error' => true,
                'message' => 'No se puede cerrar la cuenta. Hay ' . $pendientes . ' producto(s) que aún no han sido entregados.'
            ]);
        }

        DB::table('ordenes')->where('id', $id)->update(['estado' => Orden::ESTADO_POR_PAGAR]);
        return response()->json(['error' => false, 'message' => 'Cuenta cerrada y lista para cobrar']);
    }

    // POST /api/ordenes/{id}/dividir-cuenta
    public function dividirCuenta(Request $request, $id)
    {
        $user = $request->user();
        $subcuentas = $request->input('subcuentas', []);

        // $subcuentas = [
        //   [ 'mesa_sufijo' => 'a', 'items' => [ ['item_id' => 1, 'cantidad' => 1], ... ] ],
        //   [ 'mesa_sufijo' => 'b', 'items' => [ ... ] ]
        // ]

        if (!$subcuentas || count($subcuentas) < 2) {
            return response()->json(['error' => true, 'message' => 'Se requieren al menos 2 subcuentas para dividir']);
        }

        DB::beginTransaction();
        try {
            $ordenOriginal = DB::table('ordenes')->where('id', $id)->lockForUpdate()->first();
            if (!$ordenOriginal) {
                throw new \Exception('Orden no encontrada (ID: ' . $id . ')');
            }
            // Solo bloqueamos si ya fue cancelada
            if ($ordenOriginal->estado === 'cancelada' || $ordenOriginal->estado === 'dividida') {
                throw new \Exception('La orden no se puede dividir. Estado actual: ' . $ordenOriginal->estado);
            }

            if (!$this->isAdmin($user) && $ordenOriginal->mesero_id !== $user->id) {
                throw new \Exception('No tienes permiso para dividir esta cuenta');
            }

            // Validar que todos los items listados existan en la orden original y sumen las cantidades correctas
            $itemsOriginales = DB::table('orden_items')->where('orden_id', $id)->get()->keyBy('id');
            $cantidadesAsignadas = [];

            foreach ($subcuentas as $sc) {
                foreach ($sc['items'] as $it) {
                    $item_id = $it['item_id'];
                    $cant = (int) $it['cantidad'];
                    if (!isset($cantidadesAsignadas[$item_id]))
                        $cantidadesAsignadas[$item_id] = 0;
                    $cantidadesAsignadas[$item_id] += $cant;
                }
            }

            foreach ($cantidadesAsignadas as $item_id => $totalCant) {
                if (!isset($itemsOriginales[$item_id])) {
                    throw new \Exception("Item ID $item_id no pertenece a esta orden");
                }
                if ($totalCant > $itemsOriginales[$item_id]->cantidad) {
                    throw new \Exception("La suma de cantidades para el item ID $item_id excede la cantidad original");
                }
            }

            // Crear las sub-órdenes
            $mesaBase = $ordenOriginal->mesa;
            // Quitamos sufijos existentes si la mesa ya tenía uno (ej: "2a" -> "2")
            $mesaBase = preg_replace('/[a-zA-Z]+$/', '', $mesaBase);

            $nuevasOrdenesGeneradas = [];

            foreach ($subcuentas as $sc) {
                $sufijo = strtoupper(trim($sc['mesa_sufijo'])); // A, B, C...
                $nuevaMesa = $mesaBase . $sufijo;

                // Calcular nuevo total para esta subcuenta basándonos en los items
                $nuevoTotal = 0;

                // Insertar nueva orden encabezado
                $nuevaOrdenId = DB::table('ordenes')->insertGetId([
                    'mesa' => $nuevaMesa,
                    'mesero_id' => $ordenOriginal->mesero_id,
                    'total' => 0,
                    'estado' => 'entregado', // Subcuenta abierta, el mesero la cierra por separado
                    'comentarios' => "Subcuenta ($sufijo) de mesa #{$id}. " . ($ordenOriginal->comentarios ?? ''),
                    'fecha' => now()
                ]);

                foreach ($sc['items'] as $it) {
                    $item_id = $it['item_id'];
                    $cant = (int) $it['cantidad'];
                    if ($cant <= 0)
                        continue;

                    $itemOrig = $itemsOriginales[$item_id];
                    // precio_unitario is the column name in the DB; fall back to product price if 0
                    $precioUnidad = (float) ($itemOrig->precio_unitario ?? 0);
                    if ($precioUnidad == 0 && $itemOrig->producto_id) {
                        $precioUnidad = (float) (DB::table('productos')->where('id', $itemOrig->producto_id)->value('precio') ?? 0);
                    }
                    if ($precioUnidad == 0 && isset($itemOrig->precio_libre)) {
                        $precioUnidad = (float) ($itemOrig->precio_libre ?? 0);
                    }
                    $submonto = $cant * $precioUnidad;
                    $nuevoTotal += $submonto;

                    // Insertar el item en la nueva orden
                    DB::table('orden_items')->insert([
                        'orden_id' => $nuevaOrdenId,
                        'producto_id' => $itemOrig->producto_id,
                        'promo_id' => $itemOrig->promo_id ?? null,
                        'cantidad' => $cant,
                        'precio_unitario' => $precioUnidad,
                        'estado' => $itemOrig->estado,
                        'nombre_libre' => $itemOrig->nombre_libre ?? null,
                        'precio_libre' => $itemOrig->precio_libre ?? null,
                    ]);
                }

                // Actualizamos total real
                DB::table('ordenes')->where('id', $nuevaOrdenId)->update([
                    'total' => $nuevoTotal
                ]);

                $nuevasOrdenesGeneradas[] = $nuevaOrdenId;
            }

            // Marcamos la orden original como completada (ya se dividió)
            DB::table('ordenes')->where('id', $id)->update([
                'estado' => 'completada',
                'comentarios' => "Cuenta dividida en " . count($nuevasOrdenesGeneradas) . " subcuentas.",
                'total' => 0
            ]);

            DB::commit();
            return response()->json(['error' => false, 'message' => 'Cuenta dividida con éxito', 'nuevas_ordenes' => $nuevasOrdenesGeneradas]);

        } catch (\Exception $e) {
            DB::rollBack();
            return response()->json(['error' => true, 'message' => 'Error: ' . $e->getMessage()]);
        }
    }

    // POST /api/ordenes/{id}/completar
    public function completar(Request $request, $id)
    {
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada']);

        if ($orden->estado === Orden::ESTADO_COMPLETADA) {
            return response()->json(['error' => false, 'message' => 'La orden ya estaba completada']);
        }

        DB::table('ordenes')->where('id', $id)->update(['estado' => Orden::ESTADO_COMPLETADA]);
        $this->liberarMesa($orden->mesa);

        $this->logActividad($request->user()->id ?? 0, "Completó orden $id", ['orden_id' => $id]);

        return response()->json(['error' => false, 'message' => 'Orden completada y mesa liberada']);
    }

    // POST /api/ordenes/{id}/generar-precuenta
    public function generarPrecuenta(Request $request, $id)
    {
        $orden = DB::table('ordenes')
            ->leftJoin('usuarios', 'ordenes.mesero_id', '=', 'usuarios.id')
            ->select('ordenes.*', 'usuarios.usuario as mesero')
            ->where('ordenes.id', $id)
            ->first();

        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada']);

        // Sumar todos los items que NO estén cancelados para calcular el subtotal real
        $items = DB::table('orden_items as oi')
            ->leftJoin('productos as p', 'oi.producto_id', '=', 'p.id')
            ->select(
                'oi.cantidad',
                'oi.producto_id',
                'oi.nombre_libre',
                'p.nombre as nombre_producto',
                DB::raw('COALESCE(oi.precio_libre, oi.precio_unitario, p.precio) as precio_final')
            )
            ->where('oi.orden_id', $id)
            ->where('oi.estado', '!=', 'cancelado')
            ->get();

        $subtotal = 0;
        $items_array = [];
        foreach ($items as $it) {
            $precio = (float) $it->precio_final;
            $subtotal += ($precio * (int) $it->cantidad);
            $items_array[] = [
                'cantidad' => $it->cantidad,
                'nombre_producto' => $it->nombre_libre ?: $it->nombre_producto,
                'precio' => $precio
            ];
        }

        DB::table('ordenes')->where('id', $id)->update([
            'estado' => 'precuenta',
            'subtotal' => $subtotal,
            'total' => $subtotal // El total por ahora es el subtotal (antes de propina)
        ]);

        return response()->json([
            'error' => false,
            'message' => 'Precuenta generada con éxito.',
            'orden' => [
                'id' => $id,
                'mesa' => $orden->mesa,
                'mesero' => $orden->mesero,
                'created_at' => $orden->fecha,
                'subtotal' => $subtotal,
                'total' => $subtotal,
                'items' => $items_array
            ]
        ]);
    }


    // POST /api/ordenes/{id}/capturar-pago
    public function capturarPago(Request $request, $id)
    {
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden) {
            return response()->json(['error' => true, 'message' => 'Orden no encontrada'], 404);
        }

        $subtotal = (float) ($orden->subtotal ?: $orden->total ?: 0);
        $propina_monto = (float) $request->input('propina_monto', 0);
        $propina_porcentaje = $request->input('propina_porcentaje', null);
        $pagos_detalle = $request->input('pagos_detalle', []); // [{"metodo":"Efectivo","monto":500}, ...]

        if (empty($pagos_detalle)) {
            return response()->json(['error' => true, 'message' => 'Debe indicar al menos un método de pago.'], 422);
        }

        // Validar que la suma de pagos coincida con subtotal + propina
        $suma_pagos = array_sum(array_column($pagos_detalle, 'monto'));
        $total_esperado = $subtotal + $propina_monto;

        if (abs($suma_pagos - $total_esperado) > 0.05) {
            return response()->json([
                'error' => true,
                'message' => "La suma de los pagos (\${$suma_pagos}) no coincide con el total esperado (\${$total_esperado})."
            ], 422);
        }

        DB::table('ordenes')->where('id', $id)->update([
            'estado' => 'pago_capturado',
            'propina_monto' => $propina_monto,
            'propina_porcentaje' => $propina_porcentaje,
            'pagos_detalle' => json_encode($pagos_detalle),
            'total' => $total_esperado,
        ]);

        return response()->json([
            'error' => false,
            'message' => 'Pago capturado correctamente. Esperando confirmación en caja.',
            'total' => $total_esperado,
            'propina' => $propina_monto,
        ]);
    }

    // POST /api/ordenes/{id}/cobrar
    public function cobrar(Request $request, $id)
    {
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if (!$orden)
            return response()->json(['error' => true, 'message' => 'Orden no encontrada'], 404);

        // Extraer los campos de pagos avanzados
        $subtotal = (float) ($orden->subtotal ?? $orden->total ?? 0);
        $propina = (float) ($orden->propina_monto ?? 0);

        // Leer pagos del state en DB; fallback: lo que manda el request
        $json_pagos = $orden->pagos_detalle ?? '[]';
        $pagos_detalle_arr = json_decode($json_pagos, true);

        // Si no hay detalle en la BD (flujo directo heredado), crear del request
        if (empty($pagos_detalle_arr)) {
            $metodo_pago_simple = $request->input('metodo_pago', 'Efectivo');
            $pagos_detalle_arr = [['metodo' => $metodo_pago_simple, 'monto' => (float) $orden->total]];
        }

        // Construir resumen de métodos de pago
        $metodos_resumen = [];
        foreach ($pagos_detalle_arr as $p) {
            $metodo = $p['metodo'] ?? $p['nombre'] ?? 'Otro';
            $monto = (float) ($p['monto'] ?? 0);
            $metodos_resumen[$metodo] = ($metodos_resumen[$metodo] ?? 0) + $monto;
        }

        // Método principal: el de mayor monto
        $metodo_principal = 'Efectivo';
        $max_monto = 0;
        foreach ($metodos_resumen as $mp => $montoVal) {
            if ($montoVal > $max_monto) {
                $max_monto = $montoVal;
                $metodo_principal = $mp;
            }
        }

        $total_final = (float) $orden->total;

        // Actualizar tabla facturacion (legado)
        DB::table('facturacion')->updateOrInsert(
            ['orden_id' => $id],
            ['metodo_pago' => strtolower($metodo_principal)]
        );

        // Insertar en historial_ordenes
        $check_h = DB::table('historial_ordenes')->where('orden_id', $id)->exists();
        if (!$check_h) {
            $num_items = DB::table('orden_items')
                ->where('orden_id', $id)
                ->where('estado', '!=', 'cancelado')
                ->sum('cantidad') ?: 0;

            $mesero_info = DB::table('usuarios')->where('id', $orden->mesero_id)->first();
            $mesero_nombre = $mesero_info
                ? trim(($mesero_info->nombre ?? '') . ' ' . ($mesero_info->apellido ?? '')) ?: $mesero_info->usuario
                : 'N/A';

            DB::table('historial_ordenes')->insert([
                'orden_id'        => $id,
                'mesa'            => $orden->mesa,
                'fecha'           => $orden->fecha,
                'mesero_id'       => $orden->mesero_id,
                'mesero_nombre'   => $mesero_nombre,
                'num_items'       => $num_items,
                'total'           => $total_final,
                'subtotal'        => $subtotal,
                'propina'         => $propina,
                'metodos_pago'    => json_encode($metodos_resumen),
                'metodo_pago'     => strtolower($metodo_principal),
                'fecha_completado' => Carbon::now(),
            ]);
        }

        // Completar orden
        DB::table('ordenes')->where('id', $id)->update([
            'estado'           => 'completada',
            'fecha_completado' => Carbon::now(),
            'metodo_pago'      => strtolower($metodo_principal),
        ]);

        $this->liberarMesa($orden->mesa);

        return response()->json(['error' => false, 'message' => 'Orden cobrada exitosamente', 'total' => $total_final]);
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
        $producto_id = $request->input('producto_id');
        if (!$producto_id)
            return response()->json(['error' => true, 'message' => 'IDs requeridos']);

        DB::table('orden_items')->where('orden_id', $id)->where('producto_id', $producto_id)->where('estado', Orden::ESTADO_LISTA)->update(['estado' => Orden::ESTADO_ENTREGADA]);

        $pendientes = DB::table('orden_items')->where('orden_id', $id)->whereNotIn('estado', [Orden::ESTADO_ENTREGADA, 'cancelado', Orden::ESTADO_CANCELADA])->count();
        if ($pendientes === 0) {
            DB::table('ordenes')->where('id', $id)->update(['estado' => Orden::ESTADO_ENTREGADA]);
            return response()->json(['error' => false, 'message' => 'Producto entregado. Orden completa entregada.', 'orden_entregada' => true]);
        }
        return response()->json(['error' => false, 'message' => 'Producto marcado como entregado.', 'orden_entregada' => false]);
    }

    // POST /api/ordenes/{id}/entregar-todo
    public function entregarTodo(Request $request, $id)
    {
        DB::table('orden_items')->where('orden_id', $id)->where('estado', Orden::ESTADO_LISTA)->update(['estado' => Orden::ESTADO_ENTREGADA]);

        $pendientes = DB::table('orden_items')->where('orden_id', $id)->whereNotIn('estado', [Orden::ESTADO_ENTREGADA, 'cancelado', Orden::ESTADO_CANCELADA])->count();
        if ($pendientes === 0) {
            DB::table('ordenes')->where('id', $id)->update(['estado' => Orden::ESTADO_ENTREGADA]);
        }
        return response()->json(['error' => false, 'message' => 'Todos los productos listos fueron marcados como entregados.']);
    }

    // POST /api/ordenes/{id}/acusar-notificacion
    public function acusarNotificacion(Request $request, $id)
    {
        $orden = DB::table('ordenes')->where('id', $id)->first();
        if ($orden) {
            $nuevo_comentario = $orden->comentarios;
            if (strpos($nuevo_comentario, '[AGOTADO]') !== false) {
                $parts = explode('[AGOTADO]', $nuevo_comentario);
                $nuevo_comentario = trim($parts[0]);
            }
            if (strpos($nuevo_comentario, '[LLAMADO]') !== false) {
                $parts = explode('[LLAMADO]', $nuevo_comentario);
                $nuevo_comentario = trim($parts[0]);
            }
            if (strpos($nuevo_comentario, '[LISTO]') !== false) {
                $parts = explode('[LISTO]', $nuevo_comentario);
                $nuevo_comentario = trim($parts[0]);
            }
            if ($nuevo_comentario !== $orden->comentarios) {
                DB::table('ordenes')->where('id', $id)->update(['comentarios' => $nuevo_comentario]);
            }

        }
        return response()->json(['error' => false, 'message' => 'Notificación reconocida y limpiada.']);
    }


    // Helper method
    private function liberarMesa($mesa_num)
    {
        // Detectar si la mesa es una sub-mesa virtual (ej. "2A")
        $mesaFisicaNum = $mesa_num;
        if (preg_match('/^(\d+)([A-Z]+)$/i', (string) $mesa_num, $matches)) {
            $mesaFisicaNum = $matches[1];

            // Verificar si hay OTRAS submesas activas para esta mesa principal
            $activas = DB::table('ordenes')
                ->where('mesa', 'LIKE', $mesaFisicaNum . '%')
                ->whereIn('estado', ['pendiente', 'preparacion', 'listo', 'preparando', 'entregado', 'por_pagar'])
                ->count();

            // Si hay todavía submesas activas, no liberamos la principal todavía
            if ($activas > 0) {
                return;
            }
        }

        $m = DB::table('mesas')
            ->where('numero', $mesaFisicaNum)
            ->whereNull('mesa_padre_id')  // Asegurarse de encontrar el padre, no una hija
            ->first();

        if (!$m) {
            // Fallback: buscar sin restricción de padre (compat. con mesas no agrupadas)
            $m = DB::table('mesas')->where('numero', $mesaFisicaNum)->first();
        }

        if ($m) {
            // Verificar reservaciones pendientes
            $check_res = DB::table('reservaciones')
                ->where('mesa_id', $m->id)
                ->where('estado', 'pendiente')
                ->whereDate('fecha', Carbon::today())
                ->exists();

            $nuevo_estado = $check_res ? Mesa::ESTADO_RESERVADA : Mesa::ESTADO_LIBRE;

            // Obtener configuración del negocio para saber si es dinámica
            $negocio = DB::table('negocio')->where('id', 1)->first() ?: DB::table('negocio')->first();
            $esDinamica = $negocio && isset($negocio->tipo_asignacion_mesas) && $negocio->tipo_asignacion_mesas === 'dinamica';

            $updateData = ['estado' => $nuevo_estado];

            if ($esDinamica) {
                $updateData['mesero_id'] = null;
                $updateData['mesa_padre_id'] = null;

                DB::table('mesas')
                    ->where('mesa_padre_id', $m->id)
                    ->update([
                        'estado' => Mesa::ESTADO_LIBRE,
                        'mesero_id' => null,
                        'mesa_padre_id' => null
                    ]);
            }

            DB::table('mesas')->where('id', $m->id)->update($updateData);

            // Cerrar reservaciones completadas (walk-ins)
            DB::table('reservaciones')
                ->where('mesa_id', $m->id)
                ->where('estado', 'completada')
                ->whereDate('fecha', Carbon::today())
                ->whereNull('hora_salida')
                ->update(['hora_salida' => Carbon::now()]);
        }
    }
}
