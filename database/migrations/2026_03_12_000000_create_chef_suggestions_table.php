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
        Schema::create('chef_suggestions', function (Blueprint $blueprint) {
            $blueprint->id();
            $blueprint->string('nombre');
            $blueprint->text('descripcion')->nullable();
            $blueprint->decimal('precio', 10, 2);
            $blueprint->string('categoria');
            $blueprint->longText('imagen')->nullable();
            $blueprint->enum('status', ['pending', 'accepted', 'rejected'])->default('pending');
            $blueprint->unsignedBigInteger('chef_id')->nullable();
            $blueprint->timestamps();
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('chef_suggestions');
    }
};
