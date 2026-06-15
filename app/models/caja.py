from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, intpk, utcnow_naive


class Facturacion(Base):
    __tablename__ = "facturacion"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordenes.id", ondelete="CASCADE"))
    nombre_cliente: Mapped[str] = mapped_column(String(255), default="Público en General")
    rfc: Mapped[str] = mapped_column(String(13), default="XAXX010101000")
    direccion: Mapped[str | None] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(String(255))
    regimen_fiscal: Mapped[str | None] = mapped_column(String(100))
    metodo_pago: Mapped[str | None] = mapped_column(String(50))
    uso_cfdi: Mapped[str | None] = mapped_column(String(50))
    estado: Mapped[str] = mapped_column(String(20), default="activo")
    qr_enabled: Mapped[int] = mapped_column(Integer, default=1)
    token: Mapped[str | None] = mapped_column(String(36), unique=True)
    fecha_creacion: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    fecha_actualizacion: Mapped[datetime | None] = mapped_column(
        DateTime, default=utcnow_naive, onupdate=utcnow_naive
    )


class CorteCaja(Base):
    __tablename__ = "cortes_caja"

    id: Mapped[intpk]
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    tipo: Mapped[str] = mapped_column(String(10))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    monto_total: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    monto_real: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_ordenes: Mapped[int] = mapped_column(Integer, default=0)
    detalles: Mapped[Any | None] = mapped_column(JSON)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)


class AperturaCaja(Base):
    __tablename__ = "apertura_caja"

    id: Mapped[intpk]
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    monto_inicial: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    orden_inicio: Mapped[int] = mapped_column(BigInteger, default=0)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)


class CajaSesion(Base):
    __tablename__ = "caja_sesiones"

    id: Mapped[intpk]
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    usuario: Mapped[str] = mapped_column(String(255))
    monto_inicial: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    apertura: Mapped[datetime] = mapped_column(DateTime)
    cierre: Mapped[datetime | None] = mapped_column(DateTime)
    orden_inicio: Mapped[int] = mapped_column(BigInteger, default=0)
    estado: Mapped[str] = mapped_column(String(20), default="abierta")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class CorteCajero(Base):
    __tablename__ = "cortes_cajero"

    id: Mapped[intpk]
    tipo: Mapped[str] = mapped_column(String(10))
    fecha_corte: Mapped[date] = mapped_column(Date)
    hora_corte: Mapped[datetime] = mapped_column(DateTime)
    usuario: Mapped[str] = mapped_column(String(100))
    monto_total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    ordenes: Mapped[int] = mapped_column(Integer, default=0)
    detalles: Mapped[Any | None] = mapped_column(JSON)
    # Campos de conciliación financiera (agregados en auditoría 2026-06-14)
    totales_pago: Mapped[Any | None] = mapped_column(JSON)          # {"efectivo": 0, "tarjeta": 0, "transferencia": 0, "otro": 0}
    ventas_brutas: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    total_descuentos: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    total_propinas: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    monto_inicial_sesion: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class MetodoPago(Base):
    __tablename__ = "metodos_pago"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(50))
    icono: Mapped[str] = mapped_column(String(50), default="payments")
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)
