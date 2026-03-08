<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Migration: Crear tabla categorias (roles del sistema)
 *
 * Roles:
 *   1 = Administrador  (admin)
 *   2 = Mesero
 *   3 = Cocinero
 *   4 = Cajero
 */
return new class extends Migration 
{
    public function up(): void
    {
        Schema::create('categorias', function (Blueprint $table) {
            $table->id();
            $table->string('nombre', 50)->unique();
            $table->string('descripcion', 200)->nullable();
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('categorias');
    }
};
