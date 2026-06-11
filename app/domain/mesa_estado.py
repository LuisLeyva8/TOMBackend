from enum import StrEnum


class MesaEstado(StrEnum):
    LIBRE = "libre"
    OCUPADA = "ocupada"
    RESERVADA = "reservada"
    MANTENIMIENTO = "mantenimiento"
    POR_PAGAR = "por_pagar"


class TipoAsignacionMesas(StrEnum):
    ESTATICA = "estatica"
    DINAMICA = "dinamica"
