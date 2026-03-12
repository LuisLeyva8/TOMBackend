<?php

use Illuminate\Database\Migrations\Migration;
use Illuminate\Database\Schema\Blueprint;
use Illuminate\Support\Facades\Schema;

/**
 * Add optional schedule to promociones:
 *  - dias_semana : JSON array of weekday numbers (0=Sun … 6=Sat). NULL = all days.
 *  - todo_el_dia : boolean, if true the promo is active all day regardless of time.
 *  - hora_inicio : time HH:MM, start of active window (ignored when todo_el_dia).
 *  - hora_fin    : time HH:MM, end of active window   (ignored when todo_el_dia).
 */
return new class extends Migration
{
    public function up(): void
    {
        Schema::table('promociones', function (Blueprint $table) {
            // NULL means "all days"
            $table->json('dias_semana')->nullable()->after('visible_mesero');
            $table->boolean('todo_el_dia')->default(true)->after('dias_semana');
            $table->time('hora_inicio')->nullable()->after('todo_el_dia');
            $table->time('hora_fin')->nullable()->after('hora_inicio');
        });
    }

    public function down(): void
    {
        Schema::table('promociones', function (Blueprint $table) {
            $table->dropColumn(['dias_semana', 'todo_el_dia', 'hora_inicio', 'hora_fin']);
        });
    }
};
