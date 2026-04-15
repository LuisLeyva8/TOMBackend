<?php

namespace Database\Seeders;

use Illuminate\Database\Seeder;
use Illuminate\Support\Facades\DB;

/**
 * Seeder de datos demo del restaurante
 *
 * Basado en los datos de ejemplo del SQL real:
 * /sql/pos_database_completo.sql
 *
 * Inserta: 10 mesas + 16 productos reales del menú
 */
class DatosDemoSeeder extends Seeder
{
    public function run(): void
    {
        // ── Mesas ─────────────────────────────────────────────────────────────
        $mesas = [
            ['numero' => 1, 'capacidad' => 2, 'estado' => 'libre'],
            ['numero' => 2, 'capacidad' => 4, 'estado' => 'libre'],
            ['numero' => 3, 'capacidad' => 4, 'estado' => 'libre'],
            ['numero' => 4, 'capacidad' => 6, 'estado' => 'libre'],
            ['numero' => 5, 'capacidad' => 6, 'estado' => 'libre'],
            ['numero' => 6, 'capacidad' => 8, 'estado' => 'libre'],
            ['numero' => 7, 'capacidad' => 2, 'estado' => 'libre'],
            ['numero' => 8, 'capacidad' => 4, 'estado' => 'libre'],
            ['numero' => 9, 'capacidad' => 4, 'estado' => 'libre'],
            ['numero' => 10, 'capacidad' => 8, 'estado' => 'libre'],
        ];

        foreach ($mesas as $mesa) {
            DB::table('mesas')->updateOrInsert(['numero' => $mesa['numero']], $mesa);
        }

        // ── Productos (menú real del sistema) ─────────────────────────────────
        $productos = [
            // Tacos
            ['nombre' => 'Taco de Suadero', 'descripcion' => 'Taco de suadero con cilantro y cebolla', 'precio' => 25.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'TacosSuadero.png'],
            ['nombre' => 'Taco al Pastor', 'descripcion' => 'Taco al pastor con piña, cilantro y cebolla', 'precio' => 25.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'TacosPastor.png'],
            ['nombre' => 'Taco Campechano', 'descripcion' => 'Taco campechano (res y chorizo)', 'precio' => 28.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'TacosCampechano.png'],
            ['nombre' => 'Taco de Bisteck', 'descripcion' => 'Taco de bistec de res a la plancha', 'precio' => 30.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'TacosBisteck.png'],
            ['nombre' => 'Taco de Pollo', 'descripcion' => 'Taco de pollo asado con guacamole', 'precio' => 28.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'TacosPollo.png'],
            // Quesadillas
            ['nombre' => 'Quesadilla de Queso', 'descripcion' => 'Quesadilla de queso Oaxaca', 'precio' => 35.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'QuesadillaQueso.png'],
            ['nombre' => 'Quesadilla de Champiñones', 'descripcion' => 'Quesadilla de champiñones salteados', 'precio' => 40.00, 'categoria' => 'comida', 'habilitado' => 1, 'imagen_file' => 'QuesadillaChampiñones.png'],
            // Bebidas no alcohólicas
            ['nombre' => 'Coca-Cola 355ml', 'descripcion' => 'Refresco de Cola 355ml', 'precio' => 25.00, 'categoria' => 'refresco', 'habilitado' => 1, 'imagen_file' => 'CocaCola335ml.png'],
            ['nombre' => 'Agua Mineral 355ml', 'descripcion' => 'Agua mineral natural', 'precio' => 20.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'Mineral.png'],
            ['nombre' => 'Horchata', 'descripcion' => 'Agua fresca de horchata (500ml)', 'precio' => 30.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'Horchata.png'],
            ['nombre' => 'Jamaica', 'descripcion' => 'Agua fresca de jamaica (500ml)', 'precio' => 30.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'Jamaica.png'],
            ['nombre' => 'Jugo de Naranja', 'descripcion' => 'Jugo de naranja natural (400ml)', 'precio' => 35.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'JugoNaranja3.png'],
            // Alcohólicas
            ['nombre' => 'Cerveza Corona', 'descripcion' => 'Cerveza Corona 355ml', 'precio' => 45.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'Corona.png'],
            ['nombre' => 'Cerveza Modelo', 'descripcion' => 'Cerveza Modelo Especial 355ml', 'precio' => 45.00, 'categoria' => 'bebida', 'habilitado' => 1, 'imagen_file' => 'Modelo.png'],
            // Postres
            ['nombre' => 'Flan', 'descripcion' => 'Flan casero de vainilla', 'precio' => 35.00, 'categoria' => 'postre', 'habilitado' => 1, 'imagen_file' => 'Flan.png'],
            ['nombre' => 'Churros (3 pzas)', 'descripcion' => 'Churros con azúcar y canela', 'precio' => 30.00, 'categoria' => 'postre', 'habilitado' => 1, 'imagen_file' => 'Churros3piezas.png'],
        ];

        foreach ($productos as $prod) {
            $imagenFile = $prod['imagen_file'] ?? null;
            unset($prod['imagen_file']);

            $imagenBase64 = null;
            if ($imagenFile) {
                $path = database_path('seeders/imagenes/' . $imagenFile);
                if (file_exists($path)) {
                    $mime = mime_content_type($path);
                    $data = file_get_contents($path);
                    $imagenBase64 = 'data:' . $mime . ';base64,' . base64_encode($data);
                }
            }

            DB::table('productos')->updateOrInsert(
                ['nombre' => $prod['nombre']],
                array_merge($prod, ['fecha_creacion' => now(), 'imagen' => $imagenBase64, 'show_in_menu' => 1])
            );
        }

        // ── Inventario inicial ────────────────────────────────────────────────
        $inventario = [
            ['nombre' => 'Carne de res para tacos', 'cantidad' => 15, 'unidad_medida' => 'kg', 'precio_unitario' => 130.00, 'categoria' => 'Carnes', 'stock_minimo' => 5, 'proveedor' => 'Carnicería El Toro', 'codigo' => 'CR001', 'ubicacion' => 'Refrigerador 1', 'fecha_caducidad' => '2026-05-15', 'vincular_stock' => true],
            ['nombre' => 'Bistec de res', 'cantidad' => 10, 'unidad_medida' => 'kg', 'precio_unitario' => 160.00, 'categoria' => 'Carnes', 'stock_minimo' => 3, 'proveedor' => 'Carnicería El Toro', 'codigo' => 'CR002', 'ubicacion' => 'Refrigerador 1', 'fecha_caducidad' => '2026-05-10', 'vincular_stock' => true],
            ['nombre' => 'Pollo entero', 'cantidad' => 8, 'unidad_medida' => 'kg', 'precio_unitario' => 95.00, 'categoria' => 'Carnes', 'stock_minimo' => 4, 'proveedor' => 'Proveedora Avícola', 'codigo' => 'PO001', 'ubicacion' => 'Refrigerador 2', 'fecha_caducidad' => '2026-05-05', 'vincular_stock' => true],
            ['nombre' => 'Aguacate', 'cantidad' => 20, 'unidad_medida' => 'kg', 'precio_unitario' => 45.00, 'categoria' => 'Verduras', 'stock_minimo' => 8, 'proveedor' => 'Mercado Local', 'codigo' => 'AG001', 'ubicacion' => 'Almacén fresco', 'fecha_caducidad' => '2026-04-25', 'vincular_stock' => true],
            ['nombre' => 'Tomate', 'cantidad' => 15, 'unidad_medida' => 'kg', 'precio_unitario' => 22.00, 'categoria' => 'Verduras', 'stock_minimo' => 5, 'proveedor' => 'Mercado Local', 'codigo' => 'TO001', 'ubicacion' => 'Almacén fresco', 'fecha_caducidad' => '2026-04-20', 'vincular_stock' => true],
            ['nombre' => 'Cebolla', 'cantidad' => 12, 'unidad_medida' => 'kg', 'precio_unitario' => 18.00, 'categoria' => 'Verduras', 'stock_minimo' => 4, 'proveedor' => 'Mercado Local', 'codigo' => 'CE001', 'ubicacion' => 'Almacén fresco', 'fecha_caducidad' => '2026-05-20', 'vincular_stock' => true],
            ['nombre' => 'Tortillas de maíz', 'cantidad' => 200, 'unidad_medida' => 'piezas', 'precio_unitario' => 0.60, 'categoria' => 'Tortillas y Pan', 'stock_minimo' => 50, 'proveedor' => 'Tortillería La Mexicana', 'codigo' => 'TM001', 'ubicacion' => 'Alacena 1', 'fecha_caducidad' => '2026-04-18', 'vincular_stock' => true],
            ['nombre' => 'Queso Oaxaca', 'cantidad' => 5, 'unidad_medida' => 'kg', 'precio_unitario' => 120.00, 'categoria' => 'Lácteos', 'stock_minimo' => 2, 'proveedor' => 'Distribuidor de Lácteos', 'codigo' => 'QO001', 'ubicacion' => 'Refrigerador 2', 'fecha_caducidad' => '2026-05-01', 'vincular_stock' => true],
            ['nombre' => 'Frijoles', 'cantidad' => 15, 'unidad_medida' => 'kg', 'precio_unitario' => 32.00, 'categoria' => 'Granos', 'stock_minimo' => 5, 'proveedor' => 'Distribuidor Mayorista', 'codigo' => 'FR001', 'ubicacion' => 'Alacena 2', 'fecha_caducidad' => '2027-01-01', 'vincular_stock' => true],
            ['nombre' => 'Arroz', 'cantidad' => 20, 'unidad_medida' => 'kg', 'precio_unitario' => 28.00, 'categoria' => 'Granos', 'stock_minimo' => 5, 'proveedor' => 'Distribuidor Mayorista', 'codigo' => 'AR001', 'ubicacion' => 'Alacena 2', 'fecha_caducidad' => '2027-01-01', 'vincular_stock' => true],
            ['nombre' => 'Salsa verde', 'cantidad' => 8, 'unidad_medida' => 'l', 'precio_unitario' => 45.00, 'categoria' => 'Salsas', 'stock_minimo' => 2, 'proveedor' => 'Producción interna', 'codigo' => 'SV001', 'ubicacion' => 'Refrigerador 3', 'fecha_caducidad' => '2026-04-20', 'vincular_stock' => true],
            ['nombre' => 'Salsa roja', 'cantidad' => 8, 'unidad_medida' => 'l', 'precio_unitario' => 45.00, 'categoria' => 'Salsas', 'stock_minimo' => 2, 'proveedor' => 'Producción interna', 'codigo' => 'SR001', 'ubicacion' => 'Refrigerador 3', 'fecha_caducidad' => '2026-04-20', 'vincular_stock' => true],
            ['nombre' => 'Cerveza Corona', 'cantidad' => 48, 'unidad_medida' => 'botellas', 'precio_unitario' => 18.00, 'categoria' => 'Bebidas Alcohólicas', 'stock_minimo' => 24, 'proveedor' => 'Distribuidor Corona', 'codigo' => 'CE002', 'ubicacion' => 'Almacén de bebidas', 'fecha_caducidad' => '2026-12-31', 'vincular_stock' => false],
            ['nombre' => 'Refresco de Cola', 'cantidad' => 36, 'unidad_medida' => 'latas', 'precio_unitario' => 12.00, 'categoria' => 'Bebidas No Alcohólicas', 'stock_minimo' => 18, 'proveedor' => 'Distribuidor de Refrescos', 'codigo' => 'RC001', 'ubicacion' => 'Almacén de bebidas', 'fecha_caducidad' => '2026-12-31', 'vincular_stock' => false],
            ['nombre' => 'Servilletas', 'cantidad' => 50, 'unidad_medida' => 'paquetes', 'precio_unitario' => 15.00, 'categoria' => 'Desechables', 'stock_minimo' => 10, 'proveedor' => 'Proveedor de Desechables', 'codigo' => 'SE001', 'ubicacion' => 'Almacén', 'fecha_caducidad' => null, 'vincular_stock' => false],
        ];

        foreach ($inventario as $item) {
            DB::table('inventario')->updateOrInsert(
                ['codigo' => $item['codigo']],
                array_merge($item, ['descripcion' => null])
            );
        }

        $this->command->info('✅ Datos demo insertados: 10 mesas, 16 productos, 15 items de inventario.');
    }
}
