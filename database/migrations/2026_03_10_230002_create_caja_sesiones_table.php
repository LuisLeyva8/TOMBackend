<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

return new class extends Migration {
    public function up(): void
    {
        Schema::create('caja_sesiones', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('usuario_id');
            $table->string('usuario')->comment('Nombre de usuario para referencia rápida');
            $table->decimal('monto_inicial', 10, 2)->default(0);
            $table->dateTime('apertura');
            $table->dateTime('cierre')->nullable();
            $table->unsignedBigInteger('orden_inicio')->default(0)->comment('MAX id de ordenes al abrir la caja');
            $table->enum('estado', ['abierta', 'cerrada'])->default('abierta');
            $table->timestamps();

            $table->index(['usuario_id', 'estado']);
        });
    }

    public function down(): void
    {
        Schema::dropIfExists('caja_sesiones');
    }
};
