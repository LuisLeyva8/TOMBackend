<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

/**
 * Model Orden — Schema real: mesero_id, mesa VARCHAR
 */
class Orden extends Model
{
    protected $table = 'ordenes';

    // Estados de la Orden
    const ESTADO_PENDIENTE = 'pendiente';      // Creada pero no enviada (Draft - logic implemented in controller)
    const ESTADO_ENVIADA = 'pendiente';       // Enviada a cocina (Usa 'pendiente' en DB por compatibilidad)
    const ESTADO_PREPARACION = 'preparacion';
    const ESTADO_LISTA = 'listo';
    const ESTADO_ENTREGADA = 'entregado';
    const ESTADO_POR_PAGAR = 'por_pagar';    // Cuenta cerrada por mesero
    const ESTADO_COMPLETADA = 'completada';  // Pagada en caja
    const ESTADO_CANCELADA = 'cancelada';

    // Sin timestamps estándar — el schema usa campo 'fecha'
    public $timestamps = false;

    protected $fillable = [
        'mesero_id',
        'mesa',
        'mesa_id',
        'comentarios',
        'estado',
        'total',
        'fecha',
        'fecha_completado',
    ];

    protected $casts = ['total' => 'float'];

    public function mesa()
    {
        return $this->belongsTo(Mesa::class, 'mesa_id');
    }

    public function mesero()
    {
        return $this->belongsTo(Usuario::class, 'mesero_id');
    }

    public function items()
    {
        return $this->hasMany(OrdenItem::class, 'orden_id');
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
