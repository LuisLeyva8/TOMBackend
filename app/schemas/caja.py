from typing import Any

from pydantic import BaseModel


class AbrirCajaRequest(BaseModel):
    monto_inicial: float = 0.0


class CorteRequest(BaseModel):
    tipo: str = "x"
    fecha: str | None = None
    orden_inicio: int = 0
    forzar_cierre: bool = False  # True → ejecuta Corte Z aunque haya mesas abiertas


class GuardarFacturacionRequest(BaseModel):
    orden_id: int
    nombre_cliente: str = "Público en General"
    rfc: str = "XAXX010101000"
    direccion: str | None = None
    email: str | None = None
    regimen_fiscal: str | None = None
    metodo_pago: str | None = None
    uso_cfdi: str | None = None
    qr_enabled: int = 1
    re_generar: Any = None


class ToggleQrRequest(BaseModel):
    factura_id: int
    enabled: Any = None


class RevalidarAdminRequest(BaseModel):
    usuario: str | None = None
    password: str | None = None
