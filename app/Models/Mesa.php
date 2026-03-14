<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Mesa extends Model
{
    protected $table = 'mesas';
    public $timestamps = false;

    const ESTADO_LIBRE = 'libre';
    const ESTADO_OCUPADA = 'ocupada';
    const ESTADO_RESERVADA = 'reservada';
    const ESTADO_MANTENIMIENTO = 'mantenimiento';
    const ESTADO_POR_PAGAR = 'por_pagar';

    protected $fillable = ['numero', 'capacidad', 'estado', 'mesero_id', 'mesa_padre_id', 'qr_token'];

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
