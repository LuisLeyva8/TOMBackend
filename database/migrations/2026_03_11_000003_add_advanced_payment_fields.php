<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;
use Illuminate\Support\Facades\DB;

/**
 * Agrega soporte completo para la Fase 4: Tipos de pago, propina y división:
 * 1. Convierte el enum `estado` en `ordenes` a VARCHAR.
 *    Así soporta: 'precuenta', 'pago_capturado', etc., sin alterar esquemas rígidos.
 * 2. Agrega campos a `ordenes`: subtotal, propina_monto, propina_porcentaje, pagos_detalle (JSON).
 * 3. Repite en `historial_ordenes` para reportes de cierre.
 */
return new class extends Migration
{
    public function up(): void
    {
        // Convertir estado en varchar
        DB::statement("ALTER TABLE ordenes MODIFY COLUMN estado VARCHAR(50) NOT NULL DEFAULT 'pendiente'");

        Schema::table('ordenes', function (Blueprint $table) {
            $table->decimal('subtotal', 10, 2)->default(0)->after('total');
            $table->decimal('propina_monto', 10, 2)->default(0)->after('subtotal');
            $table->string('propina_porcentaje', 20)->nullable()->after('propina_monto');
            $table->json('pagos_detalle')->nullable()->after('propina_porcentaje');
            $table->string('metodo_pago', 50)->nullable()->after('pagos_detalle');
            $table->boolean('ticket_generado')->default(false)->after('metodo_pago');
        });

        Schema::table('historial_ordenes', function (Blueprint $table) {
            $table->decimal('subtotal', 10, 2)->default(0)->after('total');
            $table->decimal('propina', 10, 2)->default(0)->after('subtotal');
            $table->json('metodos_pago')->nullable()->after('propina');
            $table->string('metodo_pago', 50)->nullable()->after('metodos_pago');
        });
    }

    public function down(): void
    {
        Schema::table('ordenes', function (Blueprint $table) {
            $table->dropColumn(['subtotal', 'propina_monto', 'propina_porcentaje', 'pagos_detalle']);
        });

        DB::statement("ALTER TABLE ordenes MODIFY COLUMN estado ENUM('pendiente', 'preparacion', 'preparando', 'listo', 'entregado', 'completada', 'cancelada', 'cancelado', 'por_pagar') DEFAULT 'pendiente'");

        Schema::table('historial_ordenes', function (Blueprint $table) {
            $table->dropColumn(['subtotal', 'propina', 'metodos_pago']);
        });
    }
};
