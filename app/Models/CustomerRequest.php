<?php

namespace App\Models;

use Illuminate\Database\Eloquent\Model;

class CustomerRequest extends Model
{
    protected $table = 'customer_requests';
    
    protected $fillable = [
        'table_id',
        'waiter_id',
        'request_type',
        'message',
        'status',
    ];

    public function mesa()
    {
        return $this->belongsTo(Mesa::class, 'table_id');
    }

    public function mesero()
    {
        return $this->belongsTo(Usuario::class, 'waiter_id');
    }
}
