<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

class ChefSuggestionSeeder extends Seeder
{
    /**
     * Run the database seeds.
     */
    public function run(): void
    {
        DB::table('chef_suggestions')->insert([
            [
                'nombre' => "Especial IA: Bistec Encebollado 'El Patrón' con Arroz y Frijoles",
                'descripcion' => "Tiernas láminas de bistec de res salteadas con cebolla y tomate, servidas con arroz rojo y frijoles refritos.",
                'precio' => 155.00,
                'categoria' => 'comida',
                'imagen' => null,
                'status' => 'pending',
                'chef_id' => null,
                'created_at' => now(),
                'updated_at' => now(),
            ],
            [
                'nombre' => "Sugerencia del Chef: Pasta Penne al Chipotle con Pollo",
                'descripcion' => "Pasta penne bañada en una cremosa salsa de chipotle con trozos de pechuga de pollo a la plancha y queso parmesano.",
                'precio' => 135.00,
                'categoria' => 'comida',
                'imagen' => null,
                'status' => 'pending',
                'chef_id' => null,
                'created_at' => now(),
                'updated_at' => now(),
            ]
        ]);

        $this->command->info('👨‍🍳 Sugerencias del chef inicializadas.');
    }
}
