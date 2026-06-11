from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, Integer, Numeric, String, Text, Time

_LONGTEXT = Text(length=4294967295)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, intpk, utcnow_naive


class Producto(Base):
    __tablename__ = "productos"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str | None] = mapped_column(Text)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    categoria: Mapped[str] = mapped_column(String(50), default="general")
    imagen: Mapped[str | None] = mapped_column(_LONGTEXT)
    habilitado: Mapped[int] = mapped_column(Integer, default=1)
    show_in_menu: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha_creacion: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)


class Promocion(Base):
    __tablename__ = "promociones"

    id: Mapped[intpk]
    titulo: Mapped[str] = mapped_column(String(150))
    descripcion: Mapped[str | None] = mapped_column(Text)
    precio_especial: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    imagen: Mapped[str | None] = mapped_column(String(255))
    imagen_ai: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(20), default="borrador")
    visible_mesero: Mapped[int] = mapped_column(Integer, default=0)
    dias_semana: Mapped[list[int] | None] = mapped_column(JSON)
    todo_el_dia: Mapped[bool] = mapped_column(Boolean, default=True)
    hora_inicio: Mapped[time | None] = mapped_column(Time)
    hora_fin: Mapped[time | None] = mapped_column(Time)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class ChefSuggestion(Base):
    __tablename__ = "chef_suggestions"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(255))
    descripcion: Mapped[str | None] = mapped_column(Text)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    categoria: Mapped[str] = mapped_column(String(255))
    imagen: Mapped[str | None] = mapped_column(_LONGTEXT)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    chef_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class RecetaItem(Base):
    __tablename__ = "receta_items"

    id: Mapped[intpk]
    producto_id: Mapped[int] = mapped_column(Integer)
    inventario_id: Mapped[int] = mapped_column(Integer)
    cantidad_necesaria: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)
