<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * Model Orden — Schema real: mesero_id, mesa VARCHAR
 */
class Orden extends Model
{
    protected $table = 'ordenes';

    // Sin timestamps estándar — el schema usa campo 'fecha'
    public $timestamps = false;

    protected $fillable = [
        'mesero_id', 'mesa', 'mesa_id', 'comentarios',
        'estado', 'total', 'fecha', 'fecha_completado',
    ];

    protected $casts = ['total' => 'float'];

    public function mesa()
    {
        return $this->belongsTo(Mesa::class , 'mesa_id');
    }

    public function mesero()
    {
        return $this->belongsTo(Usuario::class , 'mesero_id');
    }

    public function items()
    {
        return $this->hasMany(OrdenItem::class , 'orden_id');
    }

    // ── Scopes útiles ────────────────────────────────────────────────────────

    public function scopeActivas($query)
    {
        return $query->whereIn('estado', ['pendiente', 'preparacion', 'preparando', 'listo', 'entregado', 'por_pagar']);
    }

    public function scopeHoy($query)
    {
        return $query->whereDate('fecha', today());
    }
}
