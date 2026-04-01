<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Factories\HasFactory;
use Illuminate\Database\Eloquent\Model;

class BiometricCredential extends Model
{
    use HasFactory;

    protected $fillable = [
        'usuario_id',
        'credential_id',
        'public_key',
        'counter',
        'nickname',
    ];

    /**
     * Get the user that owns the credential.
     */
    public function usuario()
    {
        return $this->belongsTo(Usuario::class, 'usuario_id');
    }
}
