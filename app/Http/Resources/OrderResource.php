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
            'comentarios' => $this->comentarios ?? '',
            'mesero_nombre' => $this->mesero->usuario ?? 'N/A',
            'items' => OrderItemResource::collection($this->whenLoaded('items')),
        ];
    }
}
