<?php

namespace App\Http\Resources;

use Illuminate\Http\Request;
use Illuminate\Http\Resources\Json\JsonResource;

class OrderResource extends JsonResource
{
    /**
     * Transform the resource into an array.
     *
     * @return array<string, mixed>
     */
    public function toArray(Request $request): array
    {
        return [
            'id' => $this->id,
            'mesa' => $this->mesa,
            'estado' => $this->estado,
            'total' => (float) $this->total,
            'fecha' => $this->fecha,
            'fecha_formateada' => \Carbon\Carbon::parse($this->fecha)->format('d/m/Y H:i'),
            'comentarios' => $this->comentarios ?? '',
            'mesero_nombre' => $this->mesero->usuario ?? 'N/A',
            'nombre_mesero' => $this->mesero->usuario ?? 'N/A',
            'items_count' => (int) ($this->items_count ?? 0),
            'items' => OrderItemResource::collection($this->whenLoaded('items')),
        ];
    }
}
