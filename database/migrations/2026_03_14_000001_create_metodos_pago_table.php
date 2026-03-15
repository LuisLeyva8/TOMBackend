<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Facades\DB;

return new class extends Migration {
    public function up(): void
    {
        if (!Schema::hasTable('metodos_pago')) {
            Schema::create('metodos_pago', function (Blueprint $table) {
                $table->id();
                $table->string('nombre', 50);
                $table->string('icono', 50)->default('payments');
                $table->boolean('activo')->default(true);
                $table->integer('orden')->default(0);
                $table->timestamps();
            });

            DB::table('metodos_pago')->insert([
                ['nombre' => 'Efectivo',       'icono' => 'payments',         'activo' => 1, 'orden' => 1, 'created_at' => now(), 'updated_at' => now()],
                ['nombre' => 'Tarjeta',        'icono' => 'credit_card',      'activo' => 1, 'orden' => 2, 'created_at' => now(), 'updated_at' => now()],
                ['nombre' => 'Transferencia',  'icono' => 'qr_code_scanner',  'activo' => 1, 'orden' => 3, 'created_at' => now(), 'updated_at' => now()],
                ['nombre' => 'Vales',          'icono' => 'local_offer',      'activo' => 1, 'orden' => 4, 'created_at' => now(), 'updated_at' => now()],
            ]);
        } else {
            // Add missing columns if table exists
            Schema::table('metodos_pago', function (Blueprint $table) {
                if (!Schema::hasColumn('metodos_pago', 'icono')) {
                    $table->string('icono', 50)->default('payments')->after('nombre');
                }
                if (!Schema::hasColumn('metodos_pago', 'orden')) {
                    $table->integer('orden')->default(0)->after('activo');
                }
            });
        }

        // Agregar metodo_pago y propina a historial si no existen
        if (Schema::hasTable('historial_ordenes')) {
            if (!Schema::hasColumn('historial_ordenes', 'mesero_nombre')) {
                Schema::table('historial_ordenes', function (Blueprint $table) {
                    $table->string('mesero_nombre', 100)->nullable()->after('mesero_id');
                });
            }
            if (!Schema::hasColumn('historial_ordenes', 'num_items')) {
                Schema::table('historial_ordenes', function (Blueprint $table) {
                    $table->integer('num_items')->nullable()->default(0)->after('mesero_nombre');
                });
            }
        }
    }

    public function down(): void
    {
        Schema::dropIfExists('metodos_pago');
    }
};
