<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Migration: Tablas secundarias basadas en el schema SQL real
 * Basado en: /sql/pos_database_completo.sql
 */
return new class extends Migration 
{
    public function up(): void
    {
        // ── Reservaciones ────────────────────────────────────────────────────
        // SQL real: cliente, telefono, email, fecha_hora
        Schema::create('reservaciones', function (Blueprint $table) {
            $table->id();
            $table->string('cliente', 100); // SQL real usa 'cliente', no 'nombre_cliente'
            $table->string('telefono', 20)->nullable();
            $table->string('email', 100)->nullable();
            $table->date('fecha');
            $table->time('hora');
            $table->datetime('fecha_hora'); // Campo combinado del schema real
            $table->unsignedBigInteger('mesa_id');
            $table->unsignedInteger('personas')->default(1);
            $table->text('notas')->nullable();
            $table->enum('estado', ['pendiente', 'confirmada', 'completada', 'cancelada'])->default('pendiente');
            $table->string('tipo', 30)->nullable()->comment('walk_in, reserva, etc.');
            $table->time('hora_llegada')->nullable();
            $table->time('hora_salida')->nullable();
            $table->time('hora_fin')->nullable();
            $table->timestamp('fecha_creacion')->useCurrent();
            $table->index('fecha');
            $table->index('fecha_hora');
            $table->index('mesa_id');

            $table->foreign('mesa_id')->references('id')->on('mesas')->onDelete('restrict');
        });

        // ── Eventos (calendario) ─────────────────────────────────────────────
        Schema::create('eventos', function (Blueprint $table) {
            $table->id();
            $table->string('title', 255);
            $table->datetime('start');
            $table->datetime('end')->nullable();
            $table->string('color', 10)->default('#3788d8');
            $table->string('texto', 255)->nullable();
            $table->string('estado', 50)->default('pendiente');
            $table->timestamp('created_at')->useCurrent();
            $table->timestamp('updated_at')->useCurrent()->useCurrentOnUpdate();
        });

        // ── Facturación (CFDI) ────────────────────────────────────────────────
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
            $table->tinyInteger('qr_enabled')->default(1);
            $table->string('token', 36)->unique()->nullable();
            $table->timestamp('fecha_creacion')->useCurrent();
            $table->timestamp('fecha_actualizacion')->useCurrent()->useCurrentOnUpdate();
            $table->index('orden_id');
            $table->index('rfc');

            $table->foreign('orden_id')->references('id')->on('ordenes')->onDelete('cascade');
        });

        // ── Inventario ────────────────────────────────────────────────────────
        Schema::create('inventario', function (Blueprint $table) {
            $table->id();
            $table->string('nombre', 100);
            $table->text('descripcion')->nullable();
            $table->decimal('cantidad', 10, 2)->default(0);
            $table->string('unidad_medida', 20);
            $table->decimal('precio_unitario', 10, 2)->default(0);
            $table->string('categoria', 50);
            $table->decimal('stock_minimo', 10, 2)->default(5);
            $table->timestamp('fecha_actualizacion')->useCurrent()->useCurrentOnUpdate();
            $table->string('proveedor', 100)->nullable();
            $table->string('codigo', 50)->nullable();
            $table->string('ubicacion', 100)->nullable();
            $table->index('categoria');
        });

        // ── Movimientos de Inventario ─────────────────────────────────────────
        Schema::create('movimientos_inventario', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('inventario_id');
            $table->enum('tipo_movimiento', ['entrada', 'salida', 'ajuste']);
            $table->decimal('cantidad', 10, 2);
            $table->timestamp('fecha')->useCurrent();
            $table->unsignedBigInteger('usuario_id');
            $table->string('motivo', 255)->nullable();
            $table->string('documento_referencia', 100)->nullable();
            $table->index('inventario_id');
            $table->index('fecha');

            $table->foreign('inventario_id')->references('id')->on('inventario')->onDelete('cascade');
        });

        // ── Log Actividad ─────────────────────────────────────────────────────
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

        // ── Login Logs ────────────────────────────────────────────────────────
        Schema::create('login_logs', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('usuario_id')->nullable();
            $table->datetime('fecha')->useCurrent();
            $table->string('ip', 45)->nullable();
            $table->text('user_agent')->nullable();
            $table->enum('estado', ['success', 'failed', 'logout'])->default('success');
            $table->index('usuario_id');
            $table->index('fecha');
            $table->index('estado');
        });

        // ── Cortes de Caja ────────────────────────────────────────────────────
        Schema::create('cortes_caja', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('usuario_id');
            $table->enum('tipo', ['x', 'z', 'total']);
            $table->timestamp('fecha')->useCurrent();
            $table->decimal('monto_total', 12, 2)->default(0);
            $table->unsignedInteger('total_ordenes')->default(0);
            $table->json('detalles')->nullable();
            $table->timestamp('created_at')->useCurrent();

            $table->foreign('usuario_id')->references('id')->on('usuarios')->onDelete('restrict');
        });

        // ── Apertura de Caja ──────────────────────────────────────────────────
        Schema::create('apertura_caja', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('usuario_id');
            $table->decimal('monto_inicial', 12, 2)->default(0);
            $table->unsignedBigInteger('orden_inicio')->default(0);
            $table->timestamp('fecha')->useCurrent();
            $table->timestamp('created_at')->useCurrent();

            $table->foreign('usuario_id')->references('id')->on('usuarios')->onDelete('restrict');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('apertura_caja');
        Schema::dropIfExists('cortes_caja');
        Schema::dropIfExists('login_logs');
        Schema::dropIfExists('log_actividad');
        Schema::dropIfExists('movimientos_inventario');
        Schema::dropIfExists('inventario');
        Schema::dropIfExists('facturacion');
        Schema::dropIfExists('eventos');
        Schema::dropIfExists('reservaciones');
    }
};
