from enum import StrEnum


class OrderStatus(StrEnum):
    PENDIENTE = "pendiente"
    PREPARACION = "preparacion"
    LISTO = "listo"
    ENTREGADO = "entregado"
    POR_PAGAR = "por_pagar"
    PRECUENTA = "precuenta"
    PAGO_CAPTURADO = "pago_capturado"
    COMPLETADA = "completada"
    CANCELADA = "cancelada"
    DIVIDIDA = "dividida"
    ENVIADA = "ENVIADA"

    @classmethod
    def active_statuses(cls) -> list[str]:
        return [
            cls.PENDIENTE,
            cls.PREPARACION,
            "preparando",
            cls.LISTO,
            cls.ENTREGADO,
            cls.POR_PAGAR,
        ]

    @classmethod
    def terminal_statuses(cls) -> list[str]:
        return [cls.COMPLETADA, cls.CANCELADA, "cancelado"]


class ItemStatus(StrEnum):
    PENDIENTE = "pendiente"
    PREPARACION = "preparacion"
    LISTO = "listo"
    ENTREGADO = "entregado"
    CANCELADA = "cancelada"
