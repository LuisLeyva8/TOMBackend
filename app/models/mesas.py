from datetime import date, datetime, time

from sqlalchemy import BigInteger, Date, DateTime, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, intpk, utcnow_naive
from app.models.usuarios import Usuario


class Mesa(Base):
    __tablename__ = "mesas"

    id: Mapped[intpk]
    numero: Mapped[int] = mapped_column(Integer, unique=True)
    capacidad: Mapped[int] = mapped_column(Integer, default=4)
    estado: Mapped[str] = mapped_column(String(20), default="libre")
    mesero_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="SET NULL"))
    mesa_padre_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("mesas.id", ondelete="SET NULL"))
    qr_token: Mapped[str | None] = mapped_column(String(100), unique=True)

    mesero: Mapped[Usuario | None] = relationship(lazy="joined")


class Reservacion(Base):
    """Columna real del esquema original: `cliente` (no `nombre_cliente`)."""

    __tablename__ = "reservaciones"

    id: Mapped[intpk]
    cliente: Mapped[str] = mapped_column(String(100))
    telefono: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(100))
    fecha: Mapped[date] = mapped_column(Date)
    hora: Mapped[time] = mapped_column(Time)
    fecha_hora: Mapped[datetime | None] = mapped_column(DateTime)
    mesa_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("mesas.id"))
    personas: Mapped[int] = mapped_column(Integer, default=1)
    notas: Mapped[str | None] = mapped_column(Text)
    tipo: Mapped[str | None] = mapped_column(String(30))
    hora_llegada: Mapped[time | None] = mapped_column(Time)
    hora_salida: Mapped[time | None] = mapped_column(Time)
    hora_fin: Mapped[time | None] = mapped_column(Time)
    estado: Mapped[str] = mapped_column(String(20), default="pendiente")
    fecha_creacion: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)

    mesa: Mapped[Mesa] = relationship(lazy="joined")


class CustomerRequest(Base):
    __tablename__ = "customer_requests"

    id: Mapped[intpk]
    table_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("mesas.id", ondelete="SET NULL"))
    waiter_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"))
    request_type: Mapped[str] = mapped_column(String(255))
    message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    mesa: Mapped[Mesa | None] = relationship(lazy="joined")
    mesero: Mapped[Usuario] = relationship(lazy="joined")
