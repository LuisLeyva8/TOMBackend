<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;

/**
 * FASE 4 — Usuarios iniciales del sistema
 *
 * Crea los 4 usuarios iniciales con contraseña "password"
 * almacenada con Hash::make() como especifica el requerimiento.
 *
 * Usuarios:
 *   admin     → categoria_id: 1 (Administrador)
 *   mesero1   → categoria_id: 2 (Mesero)
 *   cocinero1 → categoria_id: 3 (Cocinero)
 *   cajero1   → categoria_id: 4 (Cajero)
 *
 * Contraseña inicial para todos: "password"
 */
class UsuariosSeeder extends Seeder
{
    public function run(): void
    {
        $usuarios = [
            [
                'usuario' => 'admin',
                'nombre' => 'Administrador Principal',
                'email' => 'admin@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 1,
                'estado' => 'activo',
            ],
            [
                'usuario' => 'mesero1',
                'nombre' => 'Mesero Uno',
                'email' => 'mesero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 2,
                'estado' => 'activo',
            ],
            [
                'usuario' => 'cocinero1',
                'nombre' => 'Cocinero Uno',
                'email' => 'cocinero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 3,
                'estado' => 'activo',
            ],
            [
                'usuario' => 'cajero1',
                'nombre' => 'Cajero Uno',
                'email' => 'cajero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 4,
                'estado' => 'activo',
            ],
        ];

        foreach ($usuarios as $user) {
            DB::table('usuarios')->updateOrInsert(
            ['usuario' => $user['usuario']],
                array_merge($user, ['created_at' => now(), 'updated_at' => now()])
            );
        }

        $this->command->info('✅ Usuarios iniciales creados:');
        $this->command->table(
        ['Usuario', 'Rol', 'Contraseña'],
        [
            ['admin', 'Administrador', 'password'],
            ['mesero1', 'Mesero', 'password'],
            ['cocinero1', 'Cocinero', 'password'],
            ['cajero1', 'Cajero', 'password'],
        ]
        );
        $this->command->warn('⚠️  Cambia las contraseñas de los usuarios en producción.');
    }
}
