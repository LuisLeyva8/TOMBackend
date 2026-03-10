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
        Schema::table('usuarios', function (Blueprint $table) {
            $table->longText('foto_perfil')->nullable()->change();
        });

        Schema::table('negocio', function (Blueprint $table) {
            $table->longText('logo')->nullable()->change();
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::table('usuarios', function (Blueprint $table) {
            $table->string('foto_perfil', 255)->nullable()->change();
        });

        Schema::table('negocio', function (Blueprint $table) {
            $table->string('logo', 255)->nullable()->change();
        });
    }
};
