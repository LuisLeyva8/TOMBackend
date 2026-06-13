from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, intpk, utcnow_naive


class GrupoModificador(Base):
    """Grupo de modificadores asociado a un producto o promoción (p.ej. "Salsas", "Extras").

    Exactamente uno de `producto_id` / `promocion_id` debe estar presente.
    `seleccion_multiple=False` => el mesero solo puede elegir una opción del grupo.
    """

    __tablename__ = "grupos_modificadores"

    id: Mapped[intpk]
    producto_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("productos.id", ondelete="CASCADE"), nullable=True
    )
    promocion_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("promociones.id", ondelete="CASCADE"), nullable=True
    )
    nombre: Mapped[str] = mapped_column(String(100))
    seleccion_multiple: Mapped[bool] = mapped_column(Boolean, default=True)
    activo: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    modificadores: Mapped[list["Modificador"]] = relationship(
        back_populates="grupo", lazy="selectin", cascade="all, delete-orphan"
    )


class Modificador(Base):
    __tablename__ = "modificadores"

    id: Mapped[intpk]
    grupo_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("grupos_modificadores.id", ondelete="CASCADE"))
    nombre: Mapped[str] = mapped_column(String(100))
    precio_extra: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    por_defecto: Mapped[bool] = mapped_column(Boolean, default=False)
    activo: Mapped[int] = mapped_column(Integer, default=1)
    orden: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive, onupdate=utcnow_naive)

    grupo: Mapped[GrupoModificador] = relationship(back_populates="modificadores")
