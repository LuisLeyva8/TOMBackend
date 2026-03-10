<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Mesa extends Model
{
    protected $table = 'mesas';
    public $timestamps = false;
    protected $fillable = ['numero', 'capacidad', 'estado', 'mesero_id', 'mesa_padre_id'];

    public function ordenes()
    {
        return $this->hasMany(Orden::class, 'mesa_id');
    }
    public function reservaciones()
    {
        return $this->hasMany(Reservacion::class, 'mesa_id');
    }

    public function mesero()
    {
        return $this->belongsTo(Usuario::class, 'mesero_id');
    }
}
