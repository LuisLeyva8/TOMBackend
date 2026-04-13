<?php

namespace App\Services;

use App\Models\Orden;
use App\Models\OrdenItem;
use App\Models\Mesa;
use App\Models\Producto;
use App\Models\Promocion;
use App\Enums\OrderStatus;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;
use Exception;

class OrderService
{
    /**
     * Crea una nueva orden con sus ítems.
     */
    public function createOrder(array $data, int $userId): Orden
    {
        $mesa = $data['mesa'];
        $items = $data['items'];
        $comentarios = $data['comentarios'] ?? '';

        $this->validateMesaAvailability($mesa);

        return DB::transaction(function () use ($mesa, $items, $comentarios, $userId) {
            $total = 0;
            $itemsToInsert = [];

            foreach ($items as $item) {
                $processedItem = $this->processItem($item);
                if ($processedItem) {
                    $total += $processedItem['price'] * $processedItem['quantity'];
                    $itemsToInsert[] = $processedItem;
                }
            }

            if (empty($itemsToInsert)) {
                throw new Exception('No se seleccionaron productos válidos.');
            }

            $order = Orden::create([
                'mesero_id' => $userId,
                'mesa' => $mesa,
                'comentarios' => $comentarios,
                'estado' => OrderStatus::PENDIENTE->value,
                'fecha' => Carbon::now(),
                'total' => $total,
            ]);

            foreach ($itemsToInsert as $it) {
                $order->items()->create([
                    'producto_id' => $it['producto_id'],
                    'promo_id' => $it['promo_id'],
                    'nombre_libre' => $it['nombre_libre'],
                    'precio_libre' => $it['precio_libre'],
                    'cantidad' => $it['quantity'],
                    'estado' => OrderStatus::PENDIENTE->value,
                ]);
            }

            // Actualizar estado de la mesa
            Mesa::where('numero', $mesa)->update(['estado' => Mesa::ESTADO_OCUPADA]);

            return $order;
        });
    }

    /**
     * Agrega ítems a una orden existente.
     */
    public function addItems(int $orderId, array $items): Orden
    {
        $order = Orden::findOrFail($orderId);

        if (in_array($order->estado, [OrderStatus::POR_PAGAR->value, OrderStatus::COMPLETADA->value, OrderStatus::CANCELADA->value])) {
            throw new Exception("No se pueden agregar productos a una orden en estado {$order->estado}");
        }

        return DB::transaction(function () use ($order, $items) {
            $totalAdicional = 0;

            foreach ($items as $item) {
                $processedItem = $this->processItem($item);
                if ($processedItem) {
                    $totalAdicional += $processedItem['price'] * $processedItem['quantity'];
                    $order->items()->create([
                        'producto_id' => $processedItem['producto_id'],
                        'promo_id' => $processedItem['promo_id'],
                        'nombre_libre' => $processedItem['nombre_libre'],
                        'precio_libre' => $processedItem['precio_libre'],
                        'cantidad' => $processedItem['quantity'],
                        'estado' => OrderStatus::PENDIENTE->value,
                    ]);
                }
            }

            $order->total += $totalAdicional;
            $order->estado = OrderStatus::PENDIENTE->value;
            $order->save();

            return $order;
        });
    }

    /**
     * Cancel an entire order.
     */
    public function cancelOrder($id, $motivo, $comentarios = null, $userId = null)
    {
        $orden = Orden::findOrFail($id);

        if (in_array($orden->estado, [OrderStatus::COMPLETADA->value, OrderStatus::CANCELADA->value])) {
            throw new Exception("No se puede cancelar una orden en estado {$orden->estado}");
        }

        DB::beginTransaction();
        try {
            $orden->update([
                'estado' => OrderStatus::CANCELADA->value,
                'comentarios' => ($orden->comentarios ? $orden->comentarios . "\n" : "") . "[Cancelada] Motivo: $motivo | $comentarios"
            ]);

            // Release the table properly
            $this->liberarMesa($orden->mesa);

            // Cancel all items
            $orden->items()->update(['estado' => OrderStatus::CANCELADA->value]);

            DB::commit();
            return $orden;
        } catch (Exception $e) {
            DB::rollBack();
            throw $e;
        }
    }

    /**
     * Cancel a single item from an order.
     */
    public function cancelItem($orderId, $productoId, $cantidad, $motivo, $comentarios = null, $userId = null)
    {
        $orden = Orden::findOrFail($orderId);
        
        // Find the active item(s) for this product in the order
        $item = $orden->items()
            ->where('producto_id', $productoId)
            ->where('estado', '!=', OrderStatus::CANCELADA->value)
            ->firstOrFail();

        if ($item->estado === OrderStatus::CANCELADA->value) {
            throw new Exception("El producto ya está cancelado.");
        }

        DB::beginTransaction();
        try {
            // Business rule: Can we cancel only part of the quantity?
            // If yes, we need logic for that. For now, we cancel the entire entry as requested or based on previous logic.
            // But if the frontend sends quantity, we might want to split or just cancel this entry.
            // Given the original code, it was cancelling the full item row found.
            
            $item->update([
                'estado' => OrderStatus::CANCELADA->value,
                'motivo_rechazo' => $motivo
            ]);

            // Update comments in the main order
            $orden->comentarios = ($orden->comentarios ? $orden->comentarios . "\n" : "") . 
                "[Item Cancelado: " . ($item->producto ? $item->producto->nombre : "Producto #$productoId") . "] " .
                "Cant: $cantidad | Motivo: $motivo | $comentarios";
            
            // Subtract from total
            $precio = (float) ($item->precio_unitario ?: ($item->producto ? $item->producto->precio : $item->precio_libre));
            $orden->total -= ($precio * $cantidad); 
            $orden->save();

            DB::commit();
            return $orden;
        } catch (Exception $e) {
            DB::rollBack();
            throw $e;
        }
    }

    /**
     * Close an order account (set to por_pagar).
     */
    public function closeOrder($id)
    {
        $orden = Orden::findOrFail($id);

        if (in_array($orden->estado, [OrderStatus::COMPLETADA->value, OrderStatus::CANCELADA->value])) {
            throw new Exception("La orden ya está finalizada.");
        }

        // Check if there are pending items
        $hasPending = $orden->items()
            ->whereIn('estado', [OrderStatus::PENDIENTE->value, OrderStatus::PREPARACION->value, OrderStatus::LISTO->value])
            ->exists();

        if ($hasPending) {
            throw new Exception("No se puede cerrar la cuenta. Hay productos pendientes de entrega.");
        }

        $orden->update(['estado' => OrderStatus::POR_PAGAR->value]);
        return $orden;
    }

    /**
     * Split an order into multiple sub-orders.
     */
    public function splitOrder($id, array $subcuentas, $userId)
    {
        if (count($subcuentas) < 2) {
            throw new Exception("Se requieren al menos 2 subcuentas para dividir");
        }

        DB::beginTransaction();
        try {
            $ordenOriginal = Orden::lockForUpdate()->findOrFail($id);
            
            if (in_array($ordenOriginal->estado, [OrderStatus::COMPLETADA->value, OrderStatus::CANCELADA->value])) {
                throw new Exception("La orden no se puede dividir en su estado actual");
            }

            $itemsOriginales = $ordenOriginal->items->keyBy('id');
            $mesaBase = preg_replace('/[a-zA-Z]+$/', '', $ordenOriginal->mesa);
            $nuevasOrdenesGeneradas = [];

            foreach ($subcuentas as $sc) {
                $sufijo = strtoupper(trim($sc['mesa_sufijo']));
                $nuevaMesa = $mesaBase . $sufijo;

                $nuevaOrden = Orden::create([
                    'mesa' => $nuevaMesa,
                    'mesero_id' => $ordenOriginal->mesero_id,
                    'total' => 0,
                    'estado' => OrderStatus::ENTREGADO->value,
                    'comentarios' => "Subcuenta ($sufijo) de mesa #{$id}. " . ($ordenOriginal->comentarios ?? ''),
                    'fecha' => Carbon::now()
                ]);

                $nuevoTotal = 0;
                foreach ($sc['items'] as $it) {
                    $itemOrig = $itemsOriginales[$it['item_id']] ?? null;
                    if (!$itemOrig) continue;

                    $cant = (int) $it['cantidad'];
                    $precioUnidad = (float) ($itemOrig->precio_unitario ?: ($itemOrig->producto ? $itemOrig->producto->precio : $itemOrig->precio_libre));
                    
                    $nuevaOrden->items()->create([
                        'producto_id' => $itemOrig->producto_id,
                        'promo_id' => $itemOrig->promo_id,
                        'cantidad' => $cant,
                        'precio_unitario' => $precioUnidad,
                        'estado' => $itemOrig->estado,
                        'nombre_libre' => $itemOrig->nombre_libre,
                        'precio_libre' => $itemOrig->precio_libre,
                    ]);

                    $nuevoTotal += ($cant * $precioUnidad);
                }

                $nuevaOrden->update(['total' => $nuevoTotal]);
                $nuevasOrdenesGeneradas[] = $nuevaOrden->id;
            }

            $ordenOriginal->update([
                'estado' => OrderStatus::COMPLETADA->value,
                'comentarios' => "Cuenta dividida en " . count($nuevasOrdenesGeneradas) . " subcuentas.",
                'total' => 0
            ]);

            DB::commit();
            return $nuevasOrdenesGeneradas;
        } catch (Exception $e) {
            DB::rollBack();
            throw $e;
        }
    }

    /**
     * Capture payment info for an order.
     */
    public function capturePayment($id, array $pagosDetalle, float $propinaMonto, $propinaPorcentaje = null)
    {
        $orden = Orden::findOrFail($id);
        
        if (empty($pagosDetalle)) {
            throw new Exception("Debe indicar al menos un método de pago.");
        }

        $subtotal = (float) ($orden->subtotal ?: $orden->total);
        $totalEsperado = $subtotal + $propinaMonto;
        $sumaPagos = array_sum(array_column($pagosDetalle, 'monto'));

        if (abs($sumaPagos - $totalEsperado) > 0.05) {
            throw new Exception("La suma de los pagos (\${$sumaPagos}) no coincide con el total esperado (\${$totalEsperado}).");
        }

        $orden->update([
            'estado' => 'pago_capturado',
            'propina_monto' => $propinaMonto,
            'propina_porcentaje' => $propinaPorcentaje,
            'pagos_detalle' => json_encode($pagosDetalle),
            'total' => $totalEsperado,
        ]);

        return $orden;
    }

    /**
     * Process final payment and archive order.
     */
    public function processPayment($id, array $requestData)
    {
        $orden = Orden::findOrFail($id);

        $jsonPagos = $orden->pagos_detalle ?: '[]';
        $pagosDetalle = json_decode($jsonPagos, true);

        if (empty($pagosDetalle)) {
            $metodoSimple = $requestData['metodo_pago'] ?? 'Efectivo';
            $pagosDetalle = [['metodo' => $metodoSimple, 'monto' => $orden->total]];
        }

        $metodosResumen = [];
        foreach ($pagosDetalle as $p) {
            $metodo = $p['metodo'] ?? $p['nombre'] ?? 'Otro';
            $monto = (float) ($p['monto'] ?? 0);
            $metodosResumen[$metodo] = ($metodosResumen[$metodo] ?? 0) + $monto;
        }

        $metodoPrincipal = 'Efectivo';
        $maxMonto = 0;
        foreach ($metodosResumen as $mp => $montoVal) {
            if ($montoVal > $maxMonto) {
                $maxMonto = $montoVal;
                $metodoPrincipal = $mp;
            }
        }

        DB::beginTransaction();
        try {
            // Update facturacion
            DB::table('facturacion')->updateOrInsert(
                ['orden_id' => $id],
                ['metodo_pago' => strtolower($metodoPrincipal)]
            );

            // History log
            if (!DB::table('historial_ordenes')->where('orden_id', $id)->exists()) {
                $mesero = $orden->mesero;
                $meseroNombre = $mesero ? trim("{$mesero->nombre} {$mesero->apellido}") ?: $mesero->usuario : 'N/A';

                DB::table('historial_ordenes')->insert([
                    'orden_id' => $id,
                    'mesa' => $orden->mesa,
                    'fecha' => $orden->fecha,
                    'mesero_id' => $orden->mesero_id,
                    'mesero_nombre' => $meseroNombre,
                    'num_items' => $orden->items()->sum('cantidad'),
                    'total' => $orden->total,
                    'subtotal' => $orden->subtotal ?: $orden->total,
                    'propina' => $orden->propina_monto,
                    'metodos_pago' => json_encode($metodosResumen),
                    'metodo_pago' => strtolower($metodoPrincipal),
                    'fecha_completado' => Carbon::now(),
                ]);
            }

            $orden->update([
                'estado' => OrderStatus::COMPLETADA->value,
                'fecha_completado' => Carbon::now(),
                'metodo_pago' => strtolower($metodoPrincipal),
            ]);

            // Release the table properly
            $this->liberarMesa($orden->mesa);

            DB::commit();
            return $orden;
        } catch (Exception $e) {
            DB::rollBack();
            throw $e;
        }
    }

    /**
     * Helper to release a table and its associated sub-tables.
     */
    public function liberarMesa($mesa_num)
    {
        $mesaFisicaNum = (string)$mesa_num;
        if (preg_match('/^(\d+)([A-Z]+)$/i', $mesaFisicaNum, $matches)) {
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
            $esDinamica = $negocio && ($negocio->tipo_asignacion_mesas ?? 'estatica') === 'dinamica';

            $mesa->update(['estado' => $nuevo_estado]);

            if ($esDinamica) {
                $mesa->update(['mesero_id' => null, 'mesa_padre_id' => null]);
                Mesa::where('mesa_padre_id', $mesa->id)->update([
                    'estado' => Mesa::ESTADO_LIBRE,
                    'mesero_id' => null,
                    'mesa_padre_id' => null
                ]);
            }

            // Close reservations
            DB::table('reservaciones')
                ->where('mesa_id', $mesa->id)
                ->where('estado', 'completada')
                ->whereDate('fecha', Carbon::today())
                ->whereNull('hora_salida')
                ->update(['hora_salida' => Carbon::now()]);
        }
    }


    /**
     * Procesa un ítem (producto o promoción) para obtener su precio y datos.
     */
    private function processItem(array $item): ?array
    {
        $quantity = (int) ($item['cantidad'] ?? 0);
        if ($quantity <= 0) return null;

        if (!empty($item['promo_id'])) {
            $promo = Promocion::where('id', $item['promo_id'])->where('estado', 'aprobada')->first();
            if ($promo) {
                return [
                    'producto_id' => null,
                    'promo_id' => $promo->id,
                    'nombre_libre' => $promo->titulo,
                    'precio_libre' => (float) $promo->precio_especial,
                    'price' => (float) $promo->precio_especial,
                    'quantity' => $quantity,
                ];
            }
        }

        $productId = (int) ($item['producto_id'] ?? 0);
        if ($productId > 0) {
            $product = Producto::where('id', $productId)->where('habilitado', 1)->first();
            if ($product) {
                return [
                    'producto_id' => $product->id,
                    'promo_id' => null,
                    'nombre_libre' => null,
                    'precio_libre' => null,
                    'price' => (float) $product->precio,
                    'quantity' => $quantity,
                ];
            }
        }

        return null;
    }

    /**
     * Valida si una mesa está disponible para abrir una orden.
     */
    private function validateMesaAvailability(string $mesa): void
    {
        $cuentaCerrada = Orden::where('mesa', $mesa)
            ->where('estado', OrderStatus::POR_PAGAR->value)
            ->whereDate('fecha', Carbon::today())
            ->exists();

        if ($cuentaCerrada) {
            throw new Exception('La cuenta de esta mesa ya fue cerrada. Espera a que caja la procese.');
        }
    }
}
