<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Mesa extends Model
{
    protected $table = 'mesas';

    protected $fillable = ['numero', 'capacidad', 'estado'];

    public function ordenes()
    {
        return $this->hasMany(Orden::class , 'mesa_id');
    }
    public function reservaciones()
    {
        return $this->hasMany(Reservacion::class , 'mesa_id');
    }
}
