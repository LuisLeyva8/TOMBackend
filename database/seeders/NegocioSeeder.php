<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use App\Models\Negocio;

class NegocioSeeder extends Seeder
{
    public function run(): void
    {
        Negocio::updateOrCreate(
            ['id' => 1],
            [
                'nombre' => 'Mi Restaurante',
                'slug' => 'mi-restaurante',
                'direccion' => 'Av. Principal #123',
                'telefono' => '555-0123',
                'email' => 'contacto@mirestaurante.com',
                'horario' => '9:00 AM - 10:00 PM',
                'tipo_asignacion_mesas' => 'estatica',
                'redes_sociales' => [
                    'facebook' => 'https://facebook.com/mirestaurante',
                    'instagram' => 'https://instagram.com/mirestaurante',
                    'twitter' => '',
                    'whatsapp' => '555-9876'
                ]
            ]
        );

        $this->command->info('✅ Información del negocio inicializada.');
    }
}
