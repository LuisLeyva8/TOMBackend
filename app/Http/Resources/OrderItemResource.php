<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class OrderItemResource extends JsonResource
{
    /**
     * Transform the resource into an array.
     *
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        $precio = $this->precio_libre ?? $this->producto->precio ?? 0;
        $nombre = $this->nombre_libre ?? $this->producto->nombre ?? 'N/A';

        return [
            'item_id' => $this->id,
            'producto_id' => $this->producto_id,
            'promo_id' => $this->promo_id,
            'cantidad' => (int) $this->cantidad,
            'nombre' => $nombre,
            'precio' => (float) $precio,
            'subtotal' => (float) ($precio * $this->cantidad),
            'item_estado' => $this->estado,
        ];
    }
}
