from datetime import datetime
from typing import Any

from sqlalchemy import JSON, DateTime, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, intpk, utcnow_naive

_LONGTEXT = Text(length=4294967295)


class Negocio(Base):
    __tablename__ = "negocio"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(255))
    razon_social: Mapped[str | None] = mapped_column(String(255))
    rfc: Mapped[str | None] = mapped_column(String(13))
    slug: Mapped[str | None] = mapped_column(String(255), unique=True)
    logo: Mapped[str | None] = mapped_column(_LONGTEXT)
    direccion: Mapped[str | None] = mapped_column(String(255))
    telefono: Mapped[str | None] = mapped_column(String(255))
    email: Mapped[str | None] = mapped_column(String(255))
    horario: Mapped[str | None] = mapped_column(String(255))
    redes_sociales: Mapped[Any | None] = mapped_column(JSON)
    tipo_asignacion_mesas: Mapped[str] = mapped_column(String(20), default="estatica")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class Evento(Base):
    __tablename__ = "eventos"

    id: Mapped[intpk]
    title: Mapped[str] = mapped_column(String(255))
    start: Mapped[datetime] = mapped_column(DateTime)
    end: Mapped[datetime | None] = mapped_column(DateTime)
    color: Mapped[str] = mapped_column(String(10), default="#3788d8")
    texto: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(50), default="pendiente")
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)
