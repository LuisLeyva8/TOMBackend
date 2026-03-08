<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Migration: Crear tablas del core del sistema ServiCore
 *
 * Basado en el schema REAL de: /sql/pos_database_completo.sql
 *
 * Diferencias clave respecto al schema genérico:
 *  - ordenes.mesero_id  (no usuario_id)
 *  - ordenes.mesa       VARCHAR(20) — número de mesa como texto
 *  - ordenes.estado     incluye: pendiente, preparacion, preparando, listo, entregado, completada, cancelada, cancelado, por_pagar
 *  - orden_items NO tiene columna subtotal (calculada en runtime)
 *  - productos.imagen   LONGTEXT (base64 o path)
 *  - usuarios.apellido  columna extra del schema real
 */
return new class extends Migration 
{
    public function up(): void
    {
        // ── Mesas ────────────────────────────────────────────────────────────
        Schema::create('mesas', function (Blueprint $table) {
            $table->id();
            $table->unsignedInteger('numero')->unique();
            $table->unsignedInteger('capacidad')->default(4);
            $table->enum('estado', ['libre', 'ocupada', 'reservada', 'mantenimiento'])->default('libre');
        // Sin timestamps para respetar el schema original
        });

        // ── Productos ────────────────────────────────────────────────────────
        Schema::create('productos', function (Blueprint $table) {
            $table->id();
            $table->string('nombre', 150);
            $table->text('descripcion')->nullable();
            $table->decimal('precio', 10, 2)->default(0);
            $table->string('categoria', 50)->default('general');
            $table->longText('imagen')->nullable(); // base64 o path
            $table->tinyInteger('habilitado')->default(1);
            $table->timestamp('fecha_creacion')->useCurrent();
            $table->index('categoria');
            $table->index('habilitado');
        });

        // ── Ordenes ──────────────────────────────────────────────────────────
        // CRÍTICO: usa mesero_id y mesa como VARCHAR
        Schema::create('ordenes', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('mesero_id');
            $table->string('mesa', 20); // número de mesa como string
            $table->unsignedBigInteger('mesa_id')->nullable(); // FK a mesas (opcional)
            $table->text('comentarios')->nullable();
            $table->enum('estado', [
                'pendiente', 'preparacion', 'preparando',
                'listo', 'entregado', 'completada',
                'cancelada', 'cancelado', 'por_pagar'
            ])->default('pendiente');
            $table->decimal('total', 10, 2)->default(0);
            $table->datetime('fecha')->useCurrent();
            $table->datetime('fecha_completado')->nullable();
            $table->index(['estado', 'fecha']);
            $table->index('mesa');
            $table->index('mesero_id');

            $table->foreign('mesero_id')->references('id')->on('usuarios')->onDelete('restrict');
        });

        // ── Orden Items ───────────────────────────────────────────────────────
        Schema::create('orden_items', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('orden_id');
            $table->unsignedBigInteger('producto_id');
            $table->unsignedInteger('cantidad')->default(1);
            $table->decimal('precio_unitario', 10, 2)->nullable();
            $table->string('notas', 255)->nullable();
            $table->string('estado', 50)->default('pendiente'); // varchar para flexibilidad
            $table->index('orden_id');
            $table->index('producto_id');
            $table->index('estado');

            $table->foreign('orden_id')->references('id')->on('ordenes')->onDelete('cascade');
            $table->foreign('producto_id')->references('id')->on('productos')->onDelete('restrict');
        });

        // ── Detalle Orden (modelo reportes) ──────────────────────────────────
        Schema::create('detalle_orden', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('orden_id');
            $table->unsignedBigInteger('producto_id');
            $table->unsignedInteger('cantidad')->default(1);
            $table->decimal('precio', 10, 2)->default(0);
            // subtotal es columna generada: cantidad * precio (se calcula en query)

            $table->foreign('orden_id')->references('id')->on('ordenes')->onDelete('cascade');
            $table->foreign('producto_id')->references('id')->on('productos')->onDelete('restrict');
        });

        // ── Cancelaciones Items (trazabilidad mesero) ─────────────────────────
        Schema::create('cancelaciones_items', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('orden_id');
            $table->unsignedBigInteger('producto_id');
            $table->unsignedBigInteger('mesero_id');
            $table->unsignedInteger('cantidad');
            $table->string('motivo', 255);
            $table->text('comentarios')->nullable();
            $table->datetime('fecha')->useCurrent();
            $table->index('orden_id');
        });

        // ── Historial Ordenes (cocina) ────────────────────────────────────────
        Schema::create('historial_ordenes', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('orden_id');
            $table->string('mesa', 20);
            $table->datetime('fecha');
            $table->datetime('fecha_completado');
            $table->unsignedBigInteger('mesero_id');
            $table->string('mesero_nombre', 100)->nullable();
            $table->unsignedInteger('num_items')->nullable();
            $table->decimal('total', 10, 2)->default(0);
            $table->unsignedInteger('tiempo_preparacion')->nullable()->comment('Tiempo en minutos');
            $table->index('fecha_completado');
        });

        // ── Historial Ordenes Eliminadas ──────────────────────────────────────
        Schema::create('historial_ordenes_eliminadas', function (Blueprint $table) {
            $table->id();
            $table->datetime('fecha_eliminacion')->useCurrent();
            $table->string('eliminadas_por', 100);
            $table->unsignedInteger('cantidad_ordenes')->default(0);
            $table->unsignedInteger('mesas_liberadas')->default(0);
            $table->decimal('ventas_preservadas', 10, 2)->default(0);
            $table->text('motivo')->nullable();
            $table->json('detalle')->nullable();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('historial_ordenes_eliminadas');
        Schema::dropIfExists('historial_ordenes');
        Schema::dropIfExists('cancelaciones_items');
        Schema::dropIfExists('detalle_orden');
        Schema::dropIfExists('orden_items');
        Schema::dropIfExists('ordenes');
        Schema::dropIfExists('productos');
        Schema::dropIfExists('mesas');
    }
};
