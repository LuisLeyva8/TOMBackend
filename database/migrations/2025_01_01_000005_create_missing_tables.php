<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        // Sanctum: personal access tokens
        if (!Schema::hasTable('personal_access_tokens')) {
            Schema::create('personal_access_tokens', function (Blueprint $table) {
                $table->id();
                $table->morphs('tokenable');
                $table->string('name');
                $table->string('token', 64)->unique();
                $table->text('abilities')->nullable();
                $table->timestamp('last_used_at')->nullable();
                $table->timestamp('expires_at')->nullable();
                $table->timestamps();
            });
        }

        // Cortes de caja
        if (!Schema::hasTable('cortes_cajero')) {
            Schema::create('cortes_cajero', function (Blueprint $table) {
                $table->id();
                $table->string('tipo', 10)->comment('x, z, total');
                $table->date('fecha_corte');
                $table->dateTime('hora_corte');
                $table->string('usuario', 100);
                $table->decimal('monto_total', 10, 2)->default(0);
                $table->integer('ordenes')->default(0);
                $table->json('detalles')->nullable();
                $table->timestamps();
            });
        }

        // Cancelaciones de items de orden
        if (!Schema::hasTable('cancelaciones_items')) {
            Schema::create('cancelaciones_items', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('orden_id');
                $table->unsignedBigInteger('producto_id');
                $table->unsignedBigInteger('mesero_id');
                $table->integer('cantidad');
                $table->string('motivo', 255);
                $table->text('comentarios')->nullable();
                $table->dateTime('fecha')->useCurrent();
                $table->index('orden_id');
            });
        }

        // Facturación CFDI asociada a órdenes
        if (!Schema::hasTable('facturacion')) {
            Schema::create('facturacion', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('orden_id');
                $table->string('nombre_cliente', 255)->default('Público en General');
                $table->string('rfc', 13)->default('XAXX010101000');
                $table->text('direccion')->nullable();
                $table->string('email', 255)->nullable();
                $table->string('regimen_fiscal', 100)->nullable();
                $table->string('metodo_pago', 50)->nullable();
                $table->string('uso_cfdi', 50)->nullable();
                $table->timestamps();

                $table->index('orden_id');
                $table->index('rfc');
                $table->foreign('orden_id')->references('id')->on('ordenes')->onDelete('cascade');
            });
        }

        // Detalle de orden (usado en reportes)
        if (!Schema::hasTable('detalle_orden')) {
            Schema::create('detalle_orden', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('orden_id');
                $table->unsignedBigInteger('producto_id');
                $table->integer('cantidad')->default(1);
                $table->decimal('precio', 10, 2)->default(0);
                $table->index('orden_id');
                $table->index('producto_id');
                $table->foreign('orden_id')->references('id')->on('ordenes')->onDelete('cascade');
                $table->foreign('producto_id')->references('id')->on('productos');
            });
        }

        // Historial de cocina
        if (!Schema::hasTable('historial_ordenes')) {
            Schema::create('historial_ordenes', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('orden_id');
                $table->string('mesa', 20);
                $table->dateTime('fecha');
                $table->dateTime('fecha_completado');
                $table->unsignedBigInteger('mesero_id');
                $table->string('mesero_nombre', 100)->nullable();
                $table->integer('num_items')->nullable();
                $table->decimal('total', 10, 2)->default(0);
                $table->integer('tiempo_preparacion')->nullable()->comment('Minutos');
                $table->index('orden_id');
                $table->index('fecha_completado');
            });
        }

        // Log de actividad de empleados
        if (!Schema::hasTable('log_actividad')) {
            Schema::create('log_actividad', function (Blueprint $table) {
                $table->id();
                $table->unsignedBigInteger('user_id');
                $table->string('accion', 255);
                $table->string('ip', 45)->nullable();
                $table->text('detalles')->nullable();
                $table->timestamp('fecha')->useCurrent();
                $table->index('user_id');
                $table->index('fecha');
            });
        }

        // Historial de eliminaciones masivas (admin)
        if (!Schema::hasTable('historial_ordenes_eliminadas')) {
            Schema::create('historial_ordenes_eliminadas', function (Blueprint $table) {
                $table->id();
                $table->dateTime('fecha_eliminacion')->useCurrent();
                $table->string('eliminadas_por', 100);
                $table->integer('cantidad_ordenes')->default(0);
                $table->integer('mesas_liberadas')->default(0);
                $table->decimal('ventas_preservadas', 10, 2)->default(0);
                $table->text('motivo')->nullable();
                $table->json('detalle')->nullable();
            });
        }

        // Tabla de tokens de sesión (si se usa driver database)
        if (!Schema::hasTable('sessions')) {
            Schema::create('sessions', function (Blueprint $table) {
                $table->string('id')->primary();
                $table->foreignId('user_id')->nullable()->index();
                $table->string('ip_address', 45)->nullable();
                $table->text('user_agent')->nullable();
                $table->longText('payload');
                $table->integer('last_activity')->index();
            });
        }

        // Cache (si se usa driver database)
        if (!Schema::hasTable('cache')) {
            Schema::create('cache', function (Blueprint $table) {
                $table->string('key')->primary();
                $table->mediumText('value');
                $table->integer('expiration');
            });
        }

        if (!Schema::hasTable('cache_locks')) {
            Schema::create('cache_locks', function (Blueprint $table) {
                $table->string('key')->primary();
                $table->string('owner');
                $table->integer('expiration');
            });
        }
    }

    public function down(): void
    {
        Schema::dropIfExists('cache_locks');
        Schema::dropIfExists('cache');
        Schema::dropIfExists('sessions');
        Schema::dropIfExists('historial_ordenes_eliminadas');
        Schema::dropIfExists('log_actividad');
        Schema::dropIfExists('historial_ordenes');
        Schema::dropIfExists('detalle_orden');
        Schema::dropIfExists('facturacion');
        Schema::dropIfExists('cancelaciones_items');
        Schema::dropIfExists('cortes_cajero');
        Schema::dropIfExists('personal_access_tokens');
    }
};
