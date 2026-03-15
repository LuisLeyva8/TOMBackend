<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Add promotion support to orden_items:
 *  - Make producto_id nullable (for promo items that don't reference a product)
 *  - Add nombre_libre / precio_libre / promo_id for promo items
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('orden_items', function (Blueprint $table) {
            // Drop old FK so we can make the column nullable
            $table->dropForeign(['producto_id']);
            $table->unsignedBigInteger('producto_id')->nullable()->change();

            // Add promo support columns
            $table->unsignedBigInteger('promo_id')->nullable()->after('producto_id');
            $table->string('nombre_libre', 200)->nullable()->after('promo_id');
            $table->decimal('precio_libre', 10, 2)->nullable()->after('nombre_libre');

            // Restore FK as nullable
            $table->foreign('producto_id')->references('id')->on('productos')->onDelete('restrict');
        });
    }

    public function down(): void
    {
        Schema::table('orden_items', function (Blueprint $table) {
            $table->dropForeign(['producto_id']);
            $table->dropColumn(['promo_id', 'nombre_libre', 'precio_libre']);
            $table->unsignedBigInteger('producto_id')->nullable(false)->change();
            $table->foreign('producto_id')->references('id')->on('productos')->onDelete('restrict');
        });
    }
};
