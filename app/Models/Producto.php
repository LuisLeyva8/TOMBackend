<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Producto extends Model
{
    protected $table = 'productos';
    public $timestamps = false;

    protected $fillable = ['nombre', 'descripcion', 'precio', 'categoria', 'imagen_path', 'habilitado', 'show_in_menu'];

    protected $casts = ['precio' => 'float', 'habilitado' => 'integer', 'show_in_menu' => 'boolean'];

    public function ordenItems()
    {
        return $this->hasMany(OrdenItem::class, 'producto_id');
    }
}
