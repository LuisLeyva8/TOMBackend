<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use Carbon\Carbon;

class ReportesSeeder extends Seeder
{
    public function run(): void
    {
        $now = Carbon::now();

        // ─── Usuarios ─────────────────────────────────────────────────────────
        // Asumimos que ya hay usuarios con IDs 1-4 (admin, mesero1, cocinero1, cajero1)
        $adminId   = DB::table('usuarios')->where('usuario', 'admin')->value('id') ?? 1;
        $meseroId  = DB::table('usuarios')->where('usuario', 'mesero1')->value('id') ?? 2;
        $cajeroId  = DB::table('usuarios')->where('usuario', 'cajero1')->value('id') ?? 4;

        // ─── Productos ────────────────────────────────────────────────────────
        $productos = DB::table('productos')->get()->keyBy('nombre');

        // ─── ÓRDENES SIMULADAS (30 días) ──────────────────────────────────────
        $ordenes = [];
        $orden_items = [];

        $menu = DB::table('productos')->where('habilitado', 1)->get();
        if ($menu->isEmpty()) {
            $this->command->warn('No hay productos. Abortando seed de órdenes.');
            return;
        }

        $mesaNumeros = range(1, 10);

        for ($dia = 30; $dia >= 0; $dia--) {
            $fecha_base = Carbon::now()->subDays($dia);
            // 3-8 órdenes por día
            $num_ordenes = rand(3, 8);

            for ($o = 0; $o < $num_ordenes; $o++) {
                $hora   = rand(11, 21); // entre 11am y 9pm
                $minuto = rand(0, 59);
                $fecha  = $fecha_base->copy()->setTime($hora, $minuto, 0);
                $fecha_completado = $fecha->copy()->addMinutes(rand(20, 60));

                $mesa = $mesaNumeros[array_rand($mesaNumeros)];

                // Determinar total con items
                $items_count = rand(2, 5);
                $total = 0;
                $items_temp = [];

                for ($i = 0; $i < $items_count; $i++) {
                    $prod  = $menu[array_rand($menu->toArray())];
                    $qty   = rand(1, 3);
                    $total += $prod->precio * $qty;
                    $items_temp[] = ['prod' => $prod, 'qty' => $qty];
                }

                $orden_id = DB::table('ordenes')->insertGetId([
                    'mesero_id'       => $meseroId,
                    'mesa'            => (string)$mesa,
                    'mesa_id'         => $mesa,
                    'comentarios'     => null,
                    'estado'          => 'completada',
                    'total'           => round($total, 2),
                    'fecha'           => $fecha->format('Y-m-d H:i:s'),
                    'fecha_completado'=> $fecha_completado->format('Y-m-d H:i:s'),
                ]);

                foreach ($items_temp as $it) {
                    DB::table('orden_items')->insert([
                        'orden_id'       => $orden_id,
                        'producto_id'    => $it['prod']->id,
                        'cantidad'       => $it['qty'],
                        'precio_unitario'=> $it['prod']->precio,
                        'notas'          => null,
                        'estado'         => 'listo',
                    ]);
                }
            }
        }

        // ─── RECETA ITEMS: costo de insumos por producto ──────────────────────
        $inv = DB::table('inventario')->get()->keyBy('nombre');
        $prods = DB::table('productos')->get();

        $recetasMap = [
            'Taco de Suadero'          => [['Carne de res para tacos', 0.12], ['Tortillas de maíz', 2], ['Salsa verde', 0.05], ['Cebolla', 0.03]],
            'Taco al Pastor'           => [['Carne de res para tacos', 0.10], ['Tortillas de maíz', 2], ['Salsa roja', 0.05]],
            'Taco Campechano'          => [['Carne de res para tacos', 0.10], ['Tortillas de maíz', 2]],
            'Taco de Bisteck'          => [['Bistec de res', 0.12], ['Tortillas de maíz', 2], ['Salsa roja', 0.05]],
            'Taco de Pollo'            => [['Pollo entero', 0.12], ['Tortillas de maíz', 2], ['Aguacate', 0.05]],
            'Quesadilla de Queso'      => [['Queso Oaxaca', 0.10], ['Tortillas de maíz', 2]],
            'Quesadilla de Champiñones'=> [['Queso Oaxaca', 0.08], ['Tortillas de maíz', 2]],
            'Coca-Cola 355ml'          => [['Refresco de Cola', 1]],
            'Agua Mineral 355ml'       => [],
            'Horchata'                 => [['Arroz', 0.05]],
            'Jamaica'                  => [],
            'Jugo de Naranja'          => [],
            'Cerveza Corona'           => [['Cerveza Corona', 1]],
            'Cerveza Modelo'           => [['Cerveza Corona', 1]],
            'Flan'                     => [['Arroz', 0.01]],
            'Churros (3 pzas)'         => [],
        ];

        foreach ($prods as $prod) {
            if (isset($recetasMap[$prod->nombre])) {
                foreach ($recetasMap[$prod->nombre] as [$insumo, $cantidad]) {
                    if (isset($inv[$insumo])) {
                        DB::table('receta_items')->insertOrIgnore([
                            'producto_id'       => $prod->id,
                            'inventario_id'     => $inv[$insumo]->id,
                            'cantidad_necesaria' => $cantidad,
                            'created_at'        => $now,
                            'updated_at'        => $now,
                        ]);
                    }
                }
            }
        }

        // ─── MERMAS ──────────────────────────────────────────────────────────
        $motivos = ['Vencimiento', 'Ruptura de empaque', 'Contaminación cruzada', 'Error de preparación', 'Exceso de cocción'];
        $invItems = DB::table('inventario')->get()->values();
        for ($i = 0; $i < 15; $i++) {
            $insumo = $invItems[rand(0, count($invItems) - 1)];
            $cantidad = round(rand(1, 5) * 0.5, 1);
            DB::table('mermas')->insert([
                'inventario_id'  => $insumo->id,
                'producto_id'    => null,
                'cantidad'       => $cantidad,
                'motivo'         => $motivos[array_rand($motivos)],
                'costo_perdido'  => round($cantidad * $insumo->precio_unitario, 2),
                'fecha_registro' => Carbon::now()->subDays(rand(0, 30))->format('Y-m-d H:i:s'),
            ]);
        }

        // ─── MOVIMIENTOS DE INVENTARIO (entradas y salidas) ───────────────────
        foreach ($invItems as $insumo) {
            // Entradas del mes (compras)
            DB::table('movimientos_inventario')->insert([
                'inventario_id'       => $insumo->id,
                'tipo_movimiento'     => 'entrada',
                'cantidad'            => rand(10, 50),
                'fecha'               => Carbon::now()->subDays(rand(20, 30))->format('Y-m-d H:i:s'),
                'usuario_id'          => $adminId,
                'motivo'              => 'Compra semanal',
                'documento_referencia'=> 'OC-' . rand(100, 999),
            ]);

            // Salidas (uso en producción)
            DB::table('movimientos_inventario')->insert([
                'inventario_id'       => $insumo->id,
                'tipo_movimiento'     => 'salida',
                'cantidad'            => rand(2, 15),
                'fecha'               => Carbon::now()->subDays(rand(0, 15))->format('Y-m-d H:i:s'),
                'usuario_id'          => $adminId,
                'motivo'              => 'Uso en cocina',
                'documento_referencia'=> null,
            ]);
        }

        // ─── CANCELACIONES DE ITEMS ──────────────────────────────────────────
        $prodsArr = $prods->values()->toArray();
        $motivosCan = ['Cliente cambió de opinión', 'Error al tomar la orden', 'Producto no disponible', 'Solicitud del gerente'];

        // Tomar IDs de ordenes existentes
        $ordenIds = DB::table('ordenes')->pluck('id')->toArray();
        if (empty($ordenIds)) {
            $this->command->warn('Sin órdenes para generar cancelaciones');
        } else {
            for ($i = 0; $i < 12; $i++) {
                $prod    = $prodsArr[rand(0, count($prodsArr) - 1)];
                $ordenId = $ordenIds[array_rand($ordenIds)];
                DB::table('cancelaciones_items')->insert([
                    'orden_id'   => $ordenId,
                    'producto_id'=> $prod->id,
                    'mesero_id'  => $meseroId,
                    'cantidad'   => rand(1, 2),
                    'motivo'     => $motivosCan[array_rand($motivosCan)],
                    'comentarios'=> null,
                    'fecha'      => Carbon::now()->subDays(rand(0, 30))->format('Y-m-d H:i:s'),
                ]);
            }
        }

        // ─── CORTES DE CAJA ──────────────────────────────────────────────────
        for ($dia = 7; $dia >= 0; $dia--) {
            $ventaEsperada = rand(1200, 3500);
            $diferencia    = rand(-300, 300); // puede faltar o sobrar
            $ventaReal     = $ventaEsperada + $diferencia;

            DB::table('cortes_caja')->insert([
                'usuario_id'   => $cajeroId,
                'tipo'         => 'z',
                'fecha'        => Carbon::now()->subDays($dia)->setTime(23, 0, 0)->format('Y-m-d H:i:s'),
                'monto_total'  => $ventaEsperada,
                'monto_real'   => $ventaReal,
                'total_ordenes'=> rand(8, 20),
                'detalles'     => json_encode(['efectivo' => $ventaReal, 'tarjeta' => 0]),
                'created_at'   => Carbon::now()->subDays($dia)->format('Y-m-d H:i:s'),
            ]);
        }

        // ─── APERTURA DE CAJA ────────────────────────────────────────────────
        for ($dia = 7; $dia >= 0; $dia--) {
            DB::table('apertura_caja')->insert([
                'usuario_id'   => $cajeroId,
                'monto_inicial'=> 500.00,
                'orden_inicio' => 0,
                'fecha'        => Carbon::now()->subDays($dia)->setTime(8, 0, 0)->format('Y-m-d H:i:s'),
                'created_at'   => Carbon::now()->subDays($dia)->setTime(8, 0, 0)->format('Y-m-d H:i:s'),
            ]);
        }

        // ─── ÓRDENES DE CONSUMO INTERNO (personal/staff) ─────────────────────
        for ($i = 0; $i < 5; $i++) {
            $fecha = Carbon::now()->subDays(rand(0, 30))->setTime(14, 0, 0);
            $prod  = $prodsArr[rand(0, count($prodsArr) - 1)];
            $total = $prod->precio * rand(1, 3);

            DB::table('ordenes')->insert([
                'mesero_id'       => $meseroId,
                'mesa'            => 'personal',
                'mesa_id'         => null,
                'comentarios'     => 'consumo interno - almuerzo personal de cocina',
                'estado'          => 'completada',
                'total'           => $total,
                'fecha'           => $fecha->format('Y-m-d H:i:s'),
                'fecha_completado'=> $fecha->addMinutes(20)->format('Y-m-d H:i:s'),
            ]);
        }

        $this->command->info('✅ ReportesSeeder ejecutado correctamente con datos realistas.');
    }
}
