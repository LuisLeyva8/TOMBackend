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
        Schema::create('customer_requests', function (Blueprint $table) {
            $table->id();
            $table->unsignedBigInteger('table_id')->nullable();
            $table->unsignedBigInteger('waiter_id');
            $table->string('request_type'); // call_waiter, napkins, bill, etc.
            $table->text('message')->nullable();
            $table->enum('status', ['pending', 'in_process', 'attended'])->default('pending');
            $table->timestamps();

            $table->foreign('table_id')->references('id')->on('mesas')->onDelete('set null');
            $table->foreign('waiter_id')->references('id')->on('usuarios')->onDelete('cascade');
        });
    }

    /**
     * Reverse the migrations.
     */
    public function down(): void
    {
        Schema::dropIfExists('customer_requests');
    }
};
