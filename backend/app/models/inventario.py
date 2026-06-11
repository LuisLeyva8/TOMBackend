from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, intpk, utcnow_naive


class Inventario(Base):
    __tablename__ = "inventario"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(100))
    descripcion: Mapped[str | None] = mapped_column(Text)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    unidad_medida: Mapped[str] = mapped_column(String(20))
    precio_unitario: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    categoria: Mapped[str] = mapped_column(String(50))
    stock_minimo: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("5.00"))
    fecha_caducidad: Mapped[date | None] = mapped_column(Date)
    vincular_stock: Mapped[bool] = mapped_column(Boolean, default=False)
    proveedor: Mapped[str | None] = mapped_column(String(100))
    codigo: Mapped[str | None] = mapped_column(String(50))
    ubicacion: Mapped[str | None] = mapped_column(String(100))
    fecha_actualizacion: Mapped[datetime | None] = mapped_column(
        DateTime, default=utcnow_naive, onupdate=utcnow_naive
    )


class MovimientoInventario(Base):
    __tablename__ = "movimientos_inventario"

    id: Mapped[intpk]
    inventario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("inventario.id", ondelete="CASCADE"))
    tipo_movimiento: Mapped[str] = mapped_column(String(20))
    cantidad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    usuario_id: Mapped[int] = mapped_column(BigInteger)
    motivo: Mapped[str | None] = mapped_column(String(255))
    documento_referencia: Mapped[str | None] = mapped_column(String(100))


class Merma(Base):
    __tablename__ = "mermas"

    id: Mapped[intpk]
    producto_id: Mapped[int | None] = mapped_column(BigInteger)
    inventario_id: Mapped[int | None] = mapped_column(BigInteger)
    cantidad: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    motivo: Mapped[str] = mapped_column(String(255))
    costo_perdido: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    fecha_registro: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
