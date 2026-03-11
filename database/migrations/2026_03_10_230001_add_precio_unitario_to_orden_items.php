<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Facades\DB;

return new class extends Migration {
    public function up(): void
    {
        Schema::table('orden_items', function (Blueprint $table) {
            // Se agrega después de 'cantidad' si no existe
            if (!Schema::hasColumn('orden_items', 'precio_unitario')) {
                $table->decimal('precio_unitario', 10, 2)->default(0)->after('cantidad')
                    ->comment('Precio al momento de la orden, para historial correcto de facturación');
            }
        });

        // Rellenar el precio_unitario desde productos para registros existentes (migración de datos)
        DB::statement("
            UPDATE orden_items oi
            JOIN productos p ON p.id = oi.producto_id
            SET oi.precio_unitario = p.precio
            WHERE oi.precio_unitario = 0
        ");
    }

    public function down(): void
    {
        Schema::table('orden_items', function (Blueprint $table) {
            if (Schema::hasColumn('orden_items', 'precio_unitario')) {
                $table->dropColumn('precio_unitario');
            }
        });
    }
};
