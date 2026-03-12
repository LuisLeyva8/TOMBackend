<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class Negocio extends Model
{
    protected $table = 'negocio';
    public $timestamps = true;

    protected $fillable = [
        'nombre',
        'slug',
        'logo',
        'direccion',
        'telefono',
        'email',
        'horario',
        'redes_sociales',
        'tipo_asignacion_mesas'
    ];

    protected $casts = [
        'redes_sociales' => 'json'
    ];
}
