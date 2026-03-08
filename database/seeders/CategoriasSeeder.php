<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

/**
 * FASe 4 — Roles del sistema
 *
 * Crea las 4 categorías (roles) del sistema ServiCore.
 * Estas replican exactamente los category_id del backend PHP original:
 *   1 = Administrador
 *   2 = Mesero
 *   3 = Cocinero
 *   4 = Cajero
 */
class CategoriasSeeder extends Seeder
{
    public function run(): void
    {
        $categorias = [
            ['id' => 1, 'nombre' => 'Administrador', 'descripcion' => 'Acceso total al sistema'],
            ['id' => 2, 'nombre' => 'Mesero', 'descripcion' => 'Gestión de mesas y órdenes'],
            ['id' => 3, 'nombre' => 'Cocinero', 'descripcion' => 'Vista de cocina y actualización de órdenes'],
            ['id' => 4, 'nombre' => 'Cajero', 'descripcion' => 'Gestión de caja y pagos'],
        ];

        foreach ($categorias as $cat) {
            DB::table('categorias')->updateOrInsert(
            ['id' => $cat['id']],
                array_merge($cat, ['created_at' => now(), 'updated_at' => now()])
            );
        }

        $this->command->info('✅ Categorías (roles) creadas correctamente.');
    }
}
