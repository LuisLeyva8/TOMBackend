<?php

namespace App\Http\Controllers;

use Illuminate\Http\Request;
use App\Models\Negocio;
use App\Models\Producto;
use Illuminate\Support\Facades\DB;

class PublicMenuController extends Controller
{
    /**
     * Get the public menu for a specific restaurant slug.
     *
     * @param string $slug
     * @return \Illuminate\Http\JsonResponse
     */
    public function getMenu(string $slug)
    {
        \Illuminate\Support\Facades\Log::info('PublicMenuController@getMenu called for slug: ' . $slug);
        try {
            $negocio = Negocio::where('slug', $slug)->first();

            // Fallback if slug not found or if requesting 'main'
            if (!$negocio) {
                $negocio = Negocio::first();
            }

            if (!$negocio) {
                return response()->json([
                    'error' => true,
                    'message' => 'Configuración de negocio no encontrada.'
                ], 404);
            }

            \Illuminate\Support\Facades\Log::info('PublicMenuController: Fetching products...');
            // Fetch products that are enabled and marked to be shown in the menu
            $productos = DB::table('productos')
                ->select('nombre', 'descripcion', 'precio', 'categoria', 'imagen', 'habilitado', 'show_in_menu')
                ->where('habilitado', 1)
                ->where('show_in_menu', 1)
                ->orderBy('categoria')
                ->orderBy('nombre')
                ->get();
            \Illuminate\Support\Facades\Log::info('PublicMenuController: Products found: ' . $productos->count());

            // Group products by category
            $menuCategories = $productos->groupBy('categoria')->map(function ($items, $categoryName) {
                return [
                    'name' => (string)($categoryName ?: 'General'),
                    'products' => $items->map(function ($item) {
                        return [
                            'name' => (string)$item->nombre,
                            'description' => (string)$item->descripcion,
                            'price' => (float)$item->precio,
                            'image' => $item->imagen && !str_starts_with($item->imagen, 'data:') && !str_starts_with($item->imagen, 'http') 
                                ? url($item->imagen) 
                                : $item->imagen,
                        ];
                    })->values()->toArray()
                ];
            })->values()->toArray();

            return response()->json([
                'error' => false,
                'restaurant' => [
                    'name' => $negocio->nombre,
                    'logo' => $negocio->logo && !str_starts_with($negocio->logo, 'data:') && !str_starts_with($negocio->logo, 'http') 
                        ? url($negocio->logo) 
                        : $negocio->logo,
                    'address' => $negocio->direccion,
                    'phone' => $negocio->telefono,
                    'schedule' => $negocio->horario,
                    'social_media' => $negocio->redes_sociales,
                ],
                'categories' => $menuCategories
            ]);
        } catch (\Throwable $e) {
            return response()->json([
                'error' => true,
                'message' => 'Error al cargar el menú: ' . $e->getMessage()
            ], 500);
        }
    }
}
