from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text

_LONGTEXT = Text(length=4294967295)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, intpk, utcnow_naive


class Categoria(Base):
    __tablename__ = "categorias"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(50), unique=True)
    descripcion: Mapped[str | None] = mapped_column(String(200))
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class Usuario(Base):
    __tablename__ = "usuarios"

    id: Mapped[intpk]
    usuario: Mapped[str] = mapped_column(String(50), unique=True)
    password: Mapped[str] = mapped_column(String(255))
    nombre: Mapped[str] = mapped_column(String(100))
    apellido: Mapped[str | None] = mapped_column(String(100))
    email: Mapped[str | None] = mapped_column(String(150))
    telefono: Mapped[str | None] = mapped_column(String(20))
    foto_perfil: Mapped[str | None] = mapped_column(_LONGTEXT)
    foto: Mapped[str | None] = mapped_column(_LONGTEXT)
    categoria_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("categorias.id"), default=2)
    pregunta_seguridad: Mapped[str] = mapped_column(
        String(255), default="¿Cuál es el nombre de tu mascota favorita?"
    )
    respuesta_seguridad: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(20), default="activo")
    tema: Mapped[str] = mapped_column(String(20), default="sistema")
    qr_token: Mapped[str | None] = mapped_column(String(100), unique=True)
    limpiar_historial_at: Mapped[datetime | None] = mapped_column(DateTime)
    fecha_registro: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    ultimo_login: Mapped[datetime | None] = mapped_column(DateTime)
    remember_token: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    categoria: Mapped[Categoria] = relationship(lazy="joined")

    def nombre_completo(self) -> str:
        return f"{self.nombre} {self.apellido or ''}".strip()


class LoginLog(Base):
    __tablename__ = "login_logs"

    id: Mapped[intpk]
    usuario_id: Mapped[int | None] = mapped_column(BigInteger)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    ip: Mapped[str | None] = mapped_column(String(45))
    user_agent: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(20), default="success")


class LogActividad(Base):
    __tablename__ = "log_actividad"

    id: Mapped[intpk]
    user_id: Mapped[int] = mapped_column(BigInteger)
    accion: Mapped[str] = mapped_column(String(255))
    ip: Mapped[str | None] = mapped_column(String(45))
    detalles: Mapped[str | None] = mapped_column(Text)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class JwtBlacklist(Base):
    __tablename__ = "jwt_blacklist"

    id: Mapped[intpk]
    token: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)


class SesionEmpleado(Base):
    __tablename__ = "sesiones_empleado"

    id: Mapped[intpk]
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"))
    inicio: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    fin: Mapped[datetime | None] = mapped_column(DateTime)
    estado: Mapped[str] = mapped_column(String(20), default="abierta")  # abierta | cerrada
    ultimo_latido: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)

    usuario: Mapped[Usuario] = relationship(lazy="joined")


class BiometricCredential(Base):
    __tablename__ = "biometric_credentials"

    id: Mapped[intpk]
    usuario_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id", ondelete="CASCADE"))
    credential_id: Mapped[str] = mapped_column(Text)
    public_key: Mapped[str] = mapped_column(Text)
    counter: Mapped[int] = mapped_column(Integer, default=0)
    nickname: Mapped[str | None] = mapped_column(String(255))
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    usuario: Mapped[Usuario] = relationship(lazy="joined")
