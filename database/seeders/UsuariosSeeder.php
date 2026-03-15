<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;
use Illuminate\Support\Facades\Hash;
use Illuminate\Support\Facades\Artisan;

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
        // Crear el enlace simbólico para storage si no existe
        try {
            Artisan::call('storage:link');
        } catch (\Exception $e) {
            // Ignorar si ya existe o hay error
        }

        // Asegurar que la carpeta de perfiles exista en storage
        $storagePath = storage_path('app/public/perfiles');
        if (!file_exists($storagePath)) {
            mkdir($storagePath, 0755, true);
        }

        $usuarios = [
            [
                'usuario' => 'admin',
                'nombre' => 'Administrador Principal',
                'email' => 'admin@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 1,
                'estado' => 'activo',
                'image_name' => 'admin.png',
            ],
            [
                'usuario' => 'mesero1',
                'nombre' => 'Mesero Uno',
                'email' => 'mesero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 2,
                'estado' => 'activo',
                'image_name' => 'mesero.png',
            ],
            [
                'usuario' => 'cocinero1',
                'nombre' => 'Cocinero Uno',
                'email' => 'cocinero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 3,
                'estado' => 'activo',
                'image_name' => 'cocinero.png',
            ],
            [
                'usuario' => 'cajero1',
                'nombre' => 'Cajero Uno',
                'email' => 'cajero1@servicore.com',
                'telefono' => null,
                'password' => Hash::make('password'),
                'categoria_id' => 4,
                'estado' => 'activo',
                'image_name' => 'cajero.png',
            ],
        ];

        foreach ($usuarios as $user) {
            $imageName = $user['image_name'];
            unset($user['image_name']); // Quitar del array antes de insertar

            $sourcePath = database_path("seeders/images/roles/{$imageName}");
            $destPath = "perfiles/{$imageName}";
            
            if (file_exists($sourcePath)) {
                copy($sourcePath, storage_path("app/public/{$destPath}"));
                $relativeUrl = "/storage/{$destPath}";
                $user['foto_perfil'] = $relativeUrl;
                $user['foto'] = $relativeUrl;
            }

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
