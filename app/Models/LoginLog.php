<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class LoginLog extends Model
{
    protected $table = 'login_logs';
    public $timestamps = false;

    protected $fillable = ['usuario_id', 'ip', 'estado'];

    protected $casts = ['created_at' => 'datetime'];

    public function usuario()
    {
        return $this->belongsTo(Usuario::class , 'usuario_id');
    }
}
