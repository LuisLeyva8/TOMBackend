<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    /**
     * Run the migrations.
     */
    public function up(): void
    {
        Schema::dropIfExists('recetas_and_add_columns_to_tables');

        if (!Schema::hasTable('receta_items')) {
            Schema::create('receta_items', function (Blueprint $table) {
                $table->id();
                $table->unsignedInteger('producto_id');
                $table->unsignedInteger('inventario_id');
                $table->decimal('cantidad_necesaria', 10, 2);
                $table->timestamps();
            });
        }

        if (!Schema::hasTable('mermas')) {
            Schema::create('mermas', function (Blueprint $table) {
                $table->id();
                $table->unsignedInteger('producto_id')->nullable();
                $table->unsignedInteger('inventario_id')->nullable();
                $table->decimal('cantidad', 10, 2);
                $table->string('motivo');
                $table->decimal('costo_perdido', 10, 2);
                $table->timestamp('fecha_registro')->useCurrent();
            });
        }

        if (Schema::hasTable('cortes_caja')) {
            Schema::table('cortes_caja', function (Blueprint $table) {
                if (!Schema::hasColumn('cortes_caja', 'monto_real')) {
                    $table->decimal('monto_real', 12, 2)->default(0)->after('monto_total');
                }
            });
        }
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        if (Schema::hasTable('cortes_caja')) {
            Schema::table('cortes_caja', function (Blueprint $table) {
                if (Schema::hasColumn('cortes_caja', 'monto_real')) {
                    $table->dropColumn('monto_real');
                }
            });
        }

        Schema::dropIfExists('mermas');
        Schema::dropIfExists('receta_items');
    }
};
