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
        Schema::table('orden_items', function (Blueprint $table) {
            $table->unsignedBigInteger('promo_id')->nullable()->after('producto_id');
            $table->string('nombre_libre')->nullable()->after('promo_id');
            $table->decimal('precio_libre', 10, 2)->nullable()->after('nombre_libre');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::table('orden_items', function (Blueprint $table) {
            $table->dropColumn(['promo_id', 'nombre_libre', 'precio_libre']);
        });
    }
};
