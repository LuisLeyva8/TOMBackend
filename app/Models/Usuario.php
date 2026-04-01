<?php

namespace App\Models;

use Illuminate\Foundation\Auth\User as Authenticatable;
use Illuminate\Database\Eloquent\Relations\HasMany;
use Laravel\Sanctum\HasApiTokens;

/**
 * Model Usuario
 * Schema REAL (pos_database_completo.sql):
 *   - apellido, pregunta_seguridad, respuesta_seguridad, fecha_registro, ultimo_login
 */
class Usuario extends Authenticatable
{
    use HasApiTokens;

    protected $table = 'usuarios';
    public $timestamps = true; // Para Sanctum

    protected $fillable = [
        'usuario',
        'password',
        'nombre',
        'apellido',
        'email',
        'telefono',
        'categoria_id',
        'pregunta_seguridad',
        'respuesta_seguridad',
        'estado',
        'ultimo_login',
        'foto',
        'foto_perfil',
        'tema',
    ];

    protected $hidden = ['password', 'remember_token'];

    protected $casts = ['categoria_id' => 'integer'];

    // ── Relaciones ───────────────────────────────────────────────────────────

    public function categoria()
    {
        return $this->belongsTo(Categoria::class, 'categoria_id');
    }
    public function ordenes(): HasMany
    {
        return $this->hasMany(Orden::class, 'mesero_id');
    }
    public function loginLogs(): HasMany
    {
        return $this->hasMany(LoginLog::class, 'usuario_id');
    }

    public function biometricCredentials(): HasMany
    {
        return $this->hasMany(BiometricCredential::class, 'usuario_id');
    }

    // ── Helpers de rol ───────────────────────────────────────────────────────

    public function esAdmin(): bool
    {
        return $this->categoria_id === 1;
    }
    public function esMesero(): bool
    {
        return $this->categoria_id === 2;
    }
    public function esCocinero(): bool
    {
        return $this->categoria_id === 3;
    }
    public function esCajero(): bool
    {
        return $this->categoria_id === 4;
    }

    public function nombreCompleto(): string
    {
        return trim("{$this->nombre} " . ($this->apellido ?? ''));
    }
}
