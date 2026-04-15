<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use App\Models\Usuario;
use App\Models\Mesa;
use App\Models\Producto;
use App\Models\Orden;

class SampleDataSeeder extends Seeder
{
    public function run(): void
    {
        // 1. Datos iniciales de caja y órdenes removidos para permitir un inicio limpio.
        $this->command->info('✅ SampleDataSeeder ejecutado (entorno limpio).');

    }
}
