<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;

/**
 * DatabaseSeeder principal — orden correcto de ejecución
 */
class DatabaseSeeder extends Seeder
{
    public function run(): void
    {
        $this->call([
            CategoriasSeeder::class, // Roles (1=Admin, 2=Mesero, 3=Cocinero, 4=Cajero)
            UsuariosSeeder::class, // 4 usuarios con password hasheado
            NegocioSeeder::class, // Información del restaurante (nombre, slug, etc.)
            DatosDemoSeeder::class, // 10 mesas + 16 productos del menú + 15 inventario
            ChefSuggestionSeeder::class, // Sugerencias iniciales del chef
            SampleDataSeeder::class, // Caja abierta y órdenes iniciales
            ReportesSeeder::class,   // Datos históricos para reportes (últimos 30 días)
        ]);

        $this->command->info('');
        $this->command->info('🍽  Migración ServiCore lista.');
        $this->command->info('   Servidor: php artisan serve');
        $this->command->info('   API base: http://localhost:8000/api/');
    }
}
