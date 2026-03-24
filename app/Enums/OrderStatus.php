<?php

namespace App\Enums;

enum OrderStatus: string
{
    case PENDIENTE = 'pendiente';
    case PREPARACION = 'preparacion';
    case LISTO = 'listo';
    case ENTREGADO = 'entregado';
    case POR_PAGAR = 'por_pagar';
    case COMPLETADA = 'completada';
    case CANCELADA = 'cancelada';
    case DIVIDIDA = 'dividida';

    /**
     * Retorna una lista de estados que se consideran "activos" (en proceso).
     */
    public static function activeStatuses(): array
    {
        return [
            self::PENDIENTE->value,
            self::PREPARACION->value,
            self::LISTO->value,
            self::ENTREGADO->value,
            self::POR_PAGAR->value,
        ];
    }
}
