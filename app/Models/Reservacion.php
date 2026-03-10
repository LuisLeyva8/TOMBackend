<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Reservacion extends Model
{
    protected $table = 'reservaciones';
    public $timestamps = false;

    protected $fillable = [
        'mesa_id',
        'nombre_cliente',
        'fecha',
        'hora',
        'hora_fin',
        'hora_llegada',
        'hora_salida',
        'tipo',
        'personas',
        'estado',
    ];

    public function mesa()
    {
        return $this->belongsTo(Mesa::class, 'mesa_id');
    }
}
