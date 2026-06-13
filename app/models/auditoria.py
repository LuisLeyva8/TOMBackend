from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, BigInteger, DateTime, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, intpk, utcnow_naive


class MovimientoMesa(Base):
    """Auditoría de cambios de mesa: cambio simple, de grupo, fusión y separación."""

    __tablename__ = "movimientos_mesa"

    id: Mapped[intpk]
    orden_id: Mapped[int | None] = mapped_column(BigInteger)
    mesa_origen: Mapped[str] = mapped_column(String(50))
    mesa_destino: Mapped[str] = mapped_column(String(50))
    tipo: Mapped[str] = mapped_column(String(30), default="cambio_simple")
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    detalles: Mapped[Any | None] = mapped_column(JSON)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class MovimientoItemMesa(Base):
    """Auditoría de platillos movidos entre mesas (orden origen -> orden destino)."""

    __tablename__ = "movimientos_items_mesa"

    id: Mapped[intpk]
    orden_origen_id: Mapped[int] = mapped_column(BigInteger)
    orden_destino_id: Mapped[int] = mapped_column(BigInteger)
    mesa_origen: Mapped[str] = mapped_column(String(50))
    mesa_destino: Mapped[str] = mapped_column(String(50))
    producto_id: Mapped[int | None] = mapped_column(BigInteger)
    descripcion: Mapped[str | None] = mapped_column(String(200))
    cantidad: Mapped[int] = mapped_column(BigInteger, default=1)
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class DescuentoAplicado(Base):
    """Historial de descuentos aplicados (o retirados) sobre tickets."""

    __tablename__ = "descuentos_aplicados"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger)
    tipo: Mapped[str] = mapped_column(String(20))  # "porcentaje" | "monto"
    valor: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    subtotal_previo: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    total_final: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    motivo: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(20), default="activo")  # "activo" | "cancelado"
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
