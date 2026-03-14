<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;
use App\Http\Traits\TieneRoles;
use App\Http\Traits\Loggable;

class CajaController extends Controller
{
    use TieneRoles;  // L-03: Roles centralizados en trait compartido
    use Loggable;
    private function isAdmin($user)
    {
        return $user->categoria_id == 1; // Admin
    }

    private function isCaja($user)
    {
        return $user->categoria_id == 4; // Cajero
    }

    // POST /api/caja/abrir
    public function abrirCaja(Request $request)
    {
        $user = $request->user();
        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            return response()->json(['error' => true, 'message' => 'Sin permiso'], 403);
        }

        $monto_inicial = (float) $request->input('monto_inicial', 0.0);
        $ultima_id = (int) DB::table('ordenes')->max('id');
        $apertura = Carbon::now()->format('Y-m-d H:i:s');

        $this->logActividad($user->id, "Abrió caja", ['monto_inicial' => $monto_inicial]);

        return response()->json([
            'error' => false,
            'monto_inicial' => $monto_inicial,
            'caja_apertura' => $apertura,
            'caja_orden_inicio' => $ultima_id
        ]);
    }

    // GET /api/caja
    public function getData(Request $request)
    {
        $user = $request->user();
        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            return response()->json(['error' => true, 'message' => 'Sin permiso'], 403);
        }

        $filtro_fecha = $request->input('fecha', Carbon::today()->toDateString());
        $filtro_mesa = $request->input('mesa', '');
        $filtro_mesero = $request->input('mesero_id', '');
        $filtro_orden_id = (int) $request->input('orden_id', 0);

        $limit = (int) $request->input('limit', 10);
        $page = (int) $request->input('page', 1);

        $queryNormal = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->leftJoin('facturacion as f', function ($join) {
                $join->on('f.orden_id', '=', 'o.id')
                    ->where('f.estado', '=', 'activo');
            })
            ->whereIn('o.estado', ['completada', 'pagada'])
            ->select('o.id as orden_id', 'o.mesa', 'o.fecha', 'u.usuario as mesero_usuario', 'o.total', 'o.estado', DB::raw("COALESCE(f.metodo_pago, '') as metodo_pago"));

        if ($filtro_orden_id > 0) {
            $queryNormal->where('o.id', $filtro_orden_id);
        } else {
            if ($filtro_fecha)
                $queryNormal->whereDate('o.fecha', $filtro_fecha);
            if ($filtro_mesa)
                $queryNormal->where('o.mesa', $filtro_mesa);
            if ($this->isAdmin($user) && $filtro_mesero)
                $queryNormal->where('o.mesero_id', $filtro_mesero);
        }

        $total_registros = $queryNormal->count();
        $ordenes = $queryNormal->orderBy('o.fecha', 'desc')->paginate($limit, ['*'], 'page', $page)->items();

        // Formatear numéricos
        $ordenesArr = array_map(function ($row) {
            $row->orden_id = (int) $row->orden_id;
            $row->total = (float) $row->total;
            return (array) $row;
        }, $ordenes);

        // Canceladas
        $limit_cancel = (int) $request->input('limit_cancel', 10);
        $page_cancel = (int) $request->input('page_cancel', 1);

        $queryCanceladas = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->whereIn('o.estado', ['cancelado', 'cancelada'])
            ->whereDate('o.fecha', $filtro_fecha)
            ->select('o.id as orden_id', 'o.mesa', 'o.fecha', 'u.usuario as mesero_usuario', 'o.estado', 'o.comentarios', 'o.total');

        $total_registros_cancel = $queryCanceladas->count();
        $canceladas = $queryCanceladas->orderBy('o.fecha', 'desc')->paginate($limit_cancel, ['*'], 'page', $page_cancel)->items();

        $ordenes_canceladas = [];
        foreach ($canceladas as $row) {
            $comentarios_raw = $row->comentarios ?? '';
            $motivo = 'Sin motivo';
            $comentarios_cancel = $comentarios_raw;
            if (preg_match('/\[Cancelada\] Motivo:\s*([^|]+)\|(.*)$/s', $comentarios_raw, $matches)) {
                $motivo = trim($matches[1]);
                $comentarios_cancel = trim($matches[2]);
            }
            $ordenes_canceladas[] = [
                'orden_id' => (int) $row->orden_id,
                'mesa' => $row->mesa,
                'fecha' => $row->fecha,
                'mesero_usuario' => $row->mesero_usuario,
                'motivo_cancelacion' => $motivo,
                'comentarios_cancelacion' => $comentarios_cancel,
                'total' => (float) $row->total,
            ];
        }

        // Cortes
        $limit_cortes = (int) $request->input('limit_cortes', 10);
        $page_cortes = (int) $request->input('page_cortes', 1);
        $queryCortes = DB::table('cortes_cajero')->where('fecha_corte', $filtro_fecha);
        $total_registros_cortes = $queryCortes->count();
        $cortesItems = $queryCortes->orderBy('hora_corte', 'desc')->paginate($limit_cortes, ['*'], 'page', $page_cortes)->items();

        $cortes = array_map(function ($c) {
            return [
                'id' => (int) $c->id,
                'tipo' => strtoupper($c->tipo),
                'hora_corte' => $c->hora_corte,
                'usuario' => $c->usuario,
                'monto_total' => (float) $c->monto_total,
                'ordenes' => (int) $c->ordenes,
                'detalles' => $c->detalles ? json_decode($c->detalles, true) : [],
            ];
        }, $cortesItems);

        $fechas = DB::table('ordenes')->selectRaw('DISTINCT DATE(fecha) as fecha')->orderBy('fecha', 'desc')->pluck('fecha')->toArray();

        $meseros = [];
        if ($this->isAdmin($user)) {
            $meseros = DB::table('usuarios as u')
                ->join('ordenes as o', 'u.id', '=', 'o.mesero_id')
                ->select('u.id', 'u.usuario')
                ->distinct()
                ->orderBy('u.usuario')
                ->get()->map(function ($u) {
                    return ['id' => $u->id, 'usuario' => $u->usuario];
                })->toArray();
        }

        // M-14: Totales solo de órdenes ya cobradas (estado='completada'), no de pendientes ni por_pagar
        $queryTotales = DB::table('ordenes as o')
            ->leftJoin('facturacion as f', function ($join) {
                $join->on('f.orden_id', '=', 'o.id')
                    ->where('f.estado', '=', 'activo');
            })
            ->whereIn('o.estado', ['completada', 'pagada']);  // Solo ventas confirmadas

        if ($filtro_orden_id > 0) {
            $queryTotales->where('o.id', $filtro_orden_id);
        } else {
            if ($filtro_fecha)
                $queryTotales->whereDate('o.fecha', $filtro_fecha);
            if ($filtro_mesa)
                $queryTotales->where('o.mesa', $filtro_mesa);
            if ($this->isAdmin($user) && $filtro_mesero)
                $queryTotales->where('o.mesero_id', $filtro_mesero);
        }

        $totales = [
            'ventas' => (float) $queryTotales->sum('o.total'),
            'efectivo' => (float) (clone $queryTotales)->where(function ($q) {
                $q->where('f.metodo_pago', '01')->orWhere('f.metodo_pago', 'efectivo');
            })->sum('o.total'),
            'tarjeta' => (float) (clone $queryTotales)->where(function ($q) {
                $q->where('f.metodo_pago', '04')->orWhere('f.metodo_pago', 'tarjeta');
            })->sum('o.total'),
        ];
        $totales['otros'] = $totales['ventas'] - $totales['efectivo'] - $totales['tarjeta'];

        return response()->json([
            'error' => false,
            'ordenes' => $ordenesArr,
            'total_ordenes' => $total_registros,
            'ordenes_canceladas' => $ordenes_canceladas,
            'total_canceladas' => $total_registros_cancel,
            'cortes' => $cortes,
            'total_cortes' => $total_registros_cortes,
            'fechas' => $fechas,
            'meseros' => $meseros,
            'es_admin' => $this->isAdmin($user),
            'totales' => $totales
        ]);
    }

    // POST /api/caja/corte
    public function generarCorte(Request $request)
    {
        $user = $request->user();
        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            return response()->json(['error' => true, 'message' => 'Sin permiso'], 403);
        }

        $tipo_corte = $request->input('tipo', 'x');
        $fecha_corte = $request->input('fecha', Carbon::today()->toDateString());
        $orden_inicio = (int) $request->input('orden_inicio', 0);

        if (!in_array($tipo_corte, ['x', 'z', 'total'])) {
            return response()->json(['error' => true, 'message' => 'Tipo de corte inválido']);
        }

        $query = DB::table('ordenes as o')
            ->join('usuarios as u', 'o.mesero_id', '=', 'u.id')
            ->select('o.id', 'o.mesa', 'o.fecha', 'u.usuario as mesero', 'o.total', 'o.estado', 'o.comentarios as motivo_cancelacion')
            ->selectRaw("(SELECT GROUP_CONCAT(COALESCE(metodo_pago, '') SEPARATOR ', ') FROM facturacion WHERE orden_id = o.id) as metodos_pago");

        if ($tipo_corte === 'total') {
            $query->whereDate('o.fecha', $fecha_corte);
        } else {
            $query->where('o.id', '>', $orden_inicio);
        }

        $res = $query->orderBy('o.id', 'asc')->get();

        $lineas = [];
        $total_ordenes_caja = 0;
        $monto_total_caja = 0.0;
        $total_canceladas = 0.0;
        $contador_canceladas = 0;
        $totales_pago = ['efectivo' => 0.0, 'tarjeta' => 0.0, 'otro' => 0.0];

        $satMap = [
            '01' => 'Efectivo',
            '04' => 'Tarjeta',
            '03' => 'Transferencia',
            '02' => 'Cheque',
            '05' => 'Monedero',
            '28' => 'Tarjeta Débito',
            '99' => 'Otro'
        ];

        foreach ($res as $row) {
            $mesa = $row->mesa;
            $fecha = Carbon::parse($row->fecha)->format('d/m/Y H:i');
            $mesero = $row->mesero;
            $raw_metodos = $row->metodos_pago ?: '';
            $total = (float) $row->total;

            $metodos_arr = array_filter(array_map('trim', explode(',', $raw_metodos)));
            $metodos_labels = [];
            foreach ($metodos_arr as $m) {
                $m_upper = strtoupper($m);
                $metodos_labels[] = $satMap[$m] ?? ($satMap[$m_upper] ?? ucfirst($m));
            }
            $metodo_pago_show = !empty($metodos_labels) ? implode(', ', array_unique($metodos_labels)) : '-';

            if (in_array(strtolower($row->estado), ['cancelado', 'cancelada'])) {
                $motivo = !empty($row->motivo_cancelacion) ? $row->motivo_cancelacion : 'Sin motivo';
                $lineas[] = "Mesa $mesa | $fecha | $mesero | CANCELADA | Motivo: $motivo | $" . number_format($total, 2);
                $total_canceladas += $total;
                $contador_canceladas++;  // C-08: Solo contar canceladas, NO sumar al monto total ni a total_ordenes
            } else {
                $lineas[] = "Mesa $mesa | $fecha | $mesero | $metodo_pago_show | $" . number_format($total, 2);
                $total_ordenes_caja++;
                $monto_total_caja += $total;

                foreach ($metodos_arr as $m) {
                    if ($m == '01' || strtolower($m) == 'efectivo')
                        $totales_pago['efectivo'] += $total;
                    elseif ($m == '04' || strtolower($m) == 'tarjeta')
                        $totales_pago['tarjeta'] += $total;
                    else
                        $totales_pago['otro'] += $total;
                }
            }
        }

        $corte_id = 0;
        if ($total_ordenes_caja > 0 || $contador_canceladas > 0) {
            $corte_id = DB::table('cortes_cajero')->insertGetId([
                'tipo' => $tipo_corte,
                'fecha_corte' => $fecha_corte,
                'hora_corte' => Carbon::now(),
                'usuario' => $user->usuario ?? 'Sistema',
                'monto_total' => $monto_total_caja,
                'ordenes' => $total_ordenes_caja,
                'detalles' => json_encode($lineas, JSON_UNESCAPED_UNICODE)
            ]);

            $this->logActividad($user->id, "Generó corte $tipo_corte", ['corte_id' => $corte_id, 'monto' => $monto_total_caja]);
        }

        return response()->json([
            'error' => false,
            'tipo' => strtoupper($tipo_corte),
            'corte_id' => $corte_id,
            'lineas' => $lineas,
            'total_ordenes' => $total_ordenes_caja,
            'monto_total' => $monto_total_caja,
            'totales_pago' => [
                'efectivo' => $totales_pago['efectivo'],
                'tarjeta' => $totales_pago['tarjeta'],
                'otro' => $totales_pago['otro'],
            ],
            'canceladas' => $contador_canceladas,
            'total_canceladas' => $total_canceladas,
            'fecha_hora_corte' => Carbon::now()->format('d/m/Y H:i:s'),
            'cerrar_sesion' => ($tipo_corte === 'z'),
        ]);
    }

    // GET /api/caja/corte/{id}
    public function getCorteDetalle(Request $request, $id)
    {
        $user = $request->user();
        if (!$this->isAdmin($user) && !$this->isCaja($user)) {
            return response()->json(['error' => true, 'message' => 'Sin permiso'], 403);
        }

        $corte = DB::table('cortes_cajero')->where('id', $id)->first();
        if ($corte) {
            return response()->json([
                'error' => false,
                'id' => (int) $corte->id,
                'tipo' => strtoupper($corte->tipo),
                'fecha_corte' => $corte->fecha_corte,
                'hora_corte' => $corte->hora_corte,
                'usuario' => $corte->usuario,
                'monto_total' => (float) $corte->monto_total,
                'ordenes' => (int) $corte->ordenes,
                'detalles' => $corte->detalles ? json_decode($corte->detalles, true) : [],
            ]);
        }
        return response()->json(['error' => true, 'message' => 'Corte no encontrado'], 404);
    }
    // GET /api/caja/facturacion
    public function getFacturacion(Request $request)
    {
        $orden_id = $request->input('orden_id');
        $token = $request->input('token');

        // Si buscamos por token (Público o Vista Detalle Directa)
        if ($token) {
            $factura = DB::table('facturacion as f')
                ->leftJoin('ordenes as o', 'f.orden_id', '=', 'o.id')
                ->leftJoin('usuarios as u', 'o.mesero_id', '=', 'u.id')
                ->select('f.*', 'o.mesa', 'o.estado as orden_estado', 'o.total as orden_total', 'o.fecha as orden_fecha', 'u.usuario as mesero_nombre')
                ->where('f.token', $token)
                ->first();

            if ($factura) {
                $items = DB::table('orden_items as oi')
                    ->join('productos as p', 'oi.producto_id', '=', 'p.id')
                    ->where('oi.orden_id', $factura->orden_id)
                    ->select('oi.*', 'p.nombre as producto_nombre', 'p.precio as producto_precio')
                    ->get();

                $factura->items = $items;
                return response()->json([
                    'success' => true,
                    'datos' => $factura,
                    'history' => []
                ]);
            }
        }

        // Si buscamos por orden_id (Panel de Facturación)
        if ($orden_id) {
            $todas = DB::table('facturacion')
                ->where('orden_id', $orden_id)
                ->orderBy('fecha_creacion', 'desc')
                ->get();

            $activa = $todas->where('estado', 'activo')->first();

            return response()->json([
                'success' => true,
                'datos' => $activa, // La factura actual que se muestra en el formulario
                'history' => $todas  // El historial de todas las generadas
            ]);
        }

        return response()->json(['success' => false, 'message' => 'No hay datos de facturación'], 404);
    }

    // POST /api/caja/facturacion
    public function guardarFacturacion(Request $request)
    {
        $orden_id = $request->input('orden_id');
        $re_generar = $request->input('re_generar') === 'true';

        $data = [
            'orden_id' => $orden_id,
            'nombre_cliente' => $request->input('nombre_cliente', 'Público en General'),
            'rfc' => $request->input('rfc', 'XAXX010101000'),
            'direccion' => $request->input('direccion'),
            'email' => $request->input('email'),
            'regimen_fiscal' => $request->input('regimen_fiscal'),
            'metodo_pago' => $request->input('metodo_pago'),
            'uso_cfdi' => $request->input('uso_cfdi'),
            'qr_enabled' => $request->input('qr_enabled', 1),
            'fecha_actualizacion' => Carbon::now(),
            'estado' => 'activo'
        ];

        // Token único para la factura
        $token = bin2hex(random_bytes(16));
        $data['token'] = $token;

        if ($re_generar) {
            // Descartamos las anteriores
            DB::table('facturacion')->where('orden_id', $orden_id)->where('estado', 'activo')->update(['estado' => 'descartado']);
            // Insertamos nueva
            $data['fecha_creacion'] = Carbon::now();
            DB::table('facturacion')->insert($data);
        } else {
            // Si no existe, creamos. Si existe, actualizamos la activa.
            $factura = DB::table('facturacion')->where('orden_id', $orden_id)->where('estado', 'activo')->first();
            if ($factura) {
                // Mantenemos el token original si solo estamos editando la activa
                $data['token'] = $factura->token;
                $token = $factura->token;
                DB::table('facturacion')->where('id', $factura->id)->update($data);
            } else {
                $data['fecha_creacion'] = Carbon::now();
                DB::table('facturacion')->insert($data);
            }
        }

        return response()->json([
            'success' => true,
            'token' => $token,
            'message' => 'Factura procesada correctamente'
        ]);
    }

    // POST /api/caja/toggle-qr
    public function toggleQR(Request $request)
    {
        $factura_id = $request->input('factura_id');
        $status = $request->input('enabled') ? 1 : 0;

        DB::table('facturacion')->where('id', $factura_id)->update(['qr_enabled' => $status]);

        return response()->json(['success' => true, 'message' => 'QR actualizado']);
    }

    // POST /api/caja/revalidar-admin
    public function revalidarAdmin(Request $request)
    {
        $password = $request->input('password');
        $usuario = $request->input('usuario');

        $user = DB::table('usuarios')->where('usuario', $usuario)->where('categoria_id', 1)->first();

        if ($user && password_verify($password, $user->password)) {
            return response()->json(['success' => true]);
        }
        return response()->json(['success' => false, 'message' => 'Credenciales administrativas incorrectas'], 401);
    }
}
