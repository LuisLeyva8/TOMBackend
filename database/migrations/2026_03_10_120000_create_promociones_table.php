<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration
{
    public function up(): void
    {
        Schema::create('promociones', function (Blueprint $table) {
            $table->id();
            $table->string('titulo', 150);
            $table->text('descripcion')->nullable();
            $table->decimal('precio_especial', 10, 2)->nullable();
            $table->string('imagen')->nullable();          // imagen original subida por admin
            $table->string('imagen_ai')->nullable();       // imagen mejorada por IA
            $table->enum('estado', ['borrador', 'aprobada'])->default('borrador');
            $table->tinyInteger('visible_mesero')->default(0);
            $table->timestamps();
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('promociones');
    }
};
