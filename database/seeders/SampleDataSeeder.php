<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use App\Models\Usuario;
use App\Models\Mesa;
use App\Models\Producto;
use App\Models\Orden;

class SampleDataSeeder extends Seeder
{
    public function run(): void
    {
        // 1. Abrir Caja para cajero1
        $cajero = DB::table('usuarios')->where('usuario', 'cajero1')->first();
        
        if ($cajero) {
            DB::table('caja_sesiones')->updateOrInsert(
                ['usuario_id' => $cajero->id, 'estado' => 'abierta'],
                [
                    'usuario' => $cajero->usuario,
                    'monto_inicial' => 1000.00,
                    'apertura' => now(),
                    'orden_inicio' => DB::table('ordenes')->max('id') ?? 0,
                    'created_at' => now(),
                    'updated_at' => now(),
                ]
            );
        }

        // 2. Ocupar Mesas 1 y 2
        DB::table('mesas')->whereIn('numero', [1, 2])->update(['estado' => 'ocupada']);

        // 3. Crear Orden para Mesa 1
        $mesero = DB::table('usuarios')->where('usuario', 'mesero1')->first();
        $mesa1 = DB::table('mesas')->where('numero', 1)->first();
        $productos = DB::table('productos')->get();

        if ($mesero && $mesa1 && $productos->count() > 0) {
            // Orden Mesa 1
            $orden1Id = DB::table('ordenes')->insertGetId([
                'mesero_id' => $mesero->id,
                'mesa' => (string)$mesa1->numero,
                'mesa_id' => $mesa1->id,
                'estado' => 'pendiente',
                'total' => 0,
                'fecha' => now(),
            ]);

            // Items para Mesa 1
            $tacoSuadero = $productos->where('nombre', 'Taco de Suadero')->first();
            $cocaCola = $productos->where('nombre', 'Coca-Cola 355ml')->first();

            $total1 = 0;
            if ($tacoSuadero) {
                DB::table('orden_items')->insert([
                    'orden_id' => $orden1Id,
                    'producto_id' => $tacoSuadero->id,
                    'cantidad' => 4,
                    'precio_unitario' => $tacoSuadero->precio,
                    'estado' => 'pendiente',
                ]);
                $total1 += ($tacoSuadero->precio * 4);
            }

            if ($cocaCola) {
                DB::table('orden_items')->insert([
                    'orden_id' => $orden1Id,
                    'producto_id' => $cocaCola->id,
                    'cantidad' => 1,
                    'precio_unitario' => $cocaCola->precio,
                    'estado' => 'pendiente',
                ]);
                $total1 += $cocaCola->precio;
            }

            DB::table('ordenes')->where('id', $orden1Id)->update(['total' => $total1]);

            // Orden Mesa 2
            $mesa2 = DB::table('mesas')->where('numero', 2)->first();
            if ($mesa2) {
                $orden2Id = DB::table('ordenes')->insertGetId([
                    'mesero_id' => $mesero->id,
                    'mesa' => (string)$mesa2->numero,
                    'mesa_id' => $mesa2->id,
                    'estado' => 'pendiente',
                    'total' => 0,
                    'fecha' => now(),
                ]);

                $tacoPastor = $productos->where('nombre', 'Taco al Pastor')->first();
                $horchata = $productos->where('nombre', 'Horchata')->first();

                $total2 = 0;
                if ($tacoPastor) {
                    DB::table('orden_items')->insert([
                        'orden_id' => $orden2Id,
                        'producto_id' => $tacoPastor->id,
                        'cantidad' => 3,
                        'precio_unitario' => $tacoPastor->precio,
                        'estado' => 'pendiente',
                    ]);
                    $total2 += ($tacoPastor->precio * 3);
                }

                if ($horchata) {
                    DB::table('orden_items')->insert([
                        'orden_id' => $orden2Id,
                        'producto_id' => $horchata->id,
                        'cantidad' => 2,
                        'precio_unitario' => $horchata->precio,
                        'estado' => 'pendiente',
                    ]);
                    $total2 += ($horchata->precio * 2);
                }

                DB::table('ordenes')->where('id', $orden2Id)->update(['total' => $total2]);
            }
        }

        $this->command->info('✅ Datos de ejemplo (Caja abierta y Ordenes activas) insertados.');
    }
}
