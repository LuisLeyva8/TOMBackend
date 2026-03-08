<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Migration: Tabla usuarios con schema EXACTO del backend PHP
 * Basado en: /sql/pos_database_completo.sql
 *
 * Diferencias del schema real:
 *  - Tiene campo 'apellido'
 *  - Tiene 'pregunta_seguridad' y 'respuesta_seguridad'
 *  - 'fecha_registro' en lugar de created_at
 *  - 'ultimo_login' sin 'ultimo_logout'
 */
return new class extends Migration 
{
    public function up(): void
    {
        Schema::create('usuarios', function (Blueprint $table) {
            $table->id();
            $table->string('usuario', 50)->unique();
            $table->string('password', 255);
            $table->string('nombre', 100);
            $table->string('apellido', 100)->nullable();
            $table->string('email', 150)->nullable();
            $table->string('telefono', 20)->nullable();
            $table->unsignedBigInteger('categoria_id')->default(2);
            $table->string('pregunta_seguridad', 255)->default('¿Cuál es el nombre de tu mascota favorita?');
            $table->string('respuesta_seguridad', 255)->nullable();
            $table->enum('estado', ['activo', 'inactivo'])->default('activo');
            $table->timestamp('fecha_registro')->useCurrent();
            $table->datetime('ultimo_login')->nullable();
            $table->rememberToken(); // Para Sanctum
            $table->timestamps(); // Para Sanctum (created_at / updated_at)
            $table->index('usuario');
            $table->index('categoria_id');

            $table->foreign('categoria_id')->references('id')->on('categorias')->onDelete('restrict');
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('usuarios');
    }
};
