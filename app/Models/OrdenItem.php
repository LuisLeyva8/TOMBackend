<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class OrdenItem extends Model
{
    protected $table = 'orden_items';
    public $timestamps = false;

    protected $fillable = [
        'orden_id', 'producto_id', 'cantidad', 'precio', 'subtotal', 'estado', 'motivo_rechazo',
    ];

    public function producto()
    {
        return $this->belongsTo(Producto::class , 'producto_id');
    }
    public function orden()
    {
        return $this->belongsTo(Orden::class , 'orden_id');
    }
}
