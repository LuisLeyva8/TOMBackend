from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import JSON, BigInteger, Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, intpk, utcnow_naive
from app.models.productos import Producto
from app.models.usuarios import Usuario


class Orden(Base):
    __tablename__ = "ordenes"

    id: Mapped[intpk]
    mesero_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("usuarios.id"))
    mesa: Mapped[str] = mapped_column(String(20))
    mesa_id: Mapped[int | None] = mapped_column(BigInteger)
    personas: Mapped[int] = mapped_column(Integer, default=1)
    comentarios: Mapped[str | None] = mapped_column(Text)
    estado: Mapped[str] = mapped_column(String(50), default="pendiente")
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    descuento_tipo: Mapped[str | None] = mapped_column(String(20))
    descuento_valor: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    descuento_monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    propina_monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    propina_porcentaje: Mapped[str | None] = mapped_column(String(20))
    pagos_detalle: Mapped[Any | None] = mapped_column(JSON)
    metodo_pago: Mapped[str | None] = mapped_column(String(50))
    ticket_generado: Mapped[bool] = mapped_column(Boolean, default=False)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    fecha_completado: Mapped[datetime | None] = mapped_column(DateTime)

    mesero: Mapped[Usuario] = relationship(lazy="joined")
    items: Mapped[list["OrdenItem"]] = relationship(back_populates="orden", lazy="selectin")


class OrdenItem(Base):
    """`motivo_rechazo` existe en la DB original (no en migraciones Laravel);
    Laravel lo escribe en cancelaciones de item."""

    __tablename__ = "orden_items"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordenes.id", ondelete="CASCADE"))
    producto_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("productos.id"))
    promo_id: Mapped[int | None] = mapped_column(BigInteger)
    cantidad: Mapped[int] = mapped_column(Integer, default=1)
    precio_unitario: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    nombre_libre: Mapped[str | None] = mapped_column(String(200))
    precio_libre: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    notas: Mapped[str | None] = mapped_column(String(255))
    estado: Mapped[str] = mapped_column(String(50), default="pendiente")
    motivo_rechazo: Mapped[str | None] = mapped_column(String(255))
    fecha_preparado: Mapped[datetime | None] = mapped_column(DateTime)
    fecha_entregado: Mapped[datetime | None] = mapped_column(DateTime)
    descuento_tipo: Mapped[str | None] = mapped_column(String(20))
    descuento_valor: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    descuento_monto: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    orden: Mapped[Orden] = relationship(back_populates="items")
    producto: Mapped[Producto | None] = relationship(lazy="joined")
    modificadores: Mapped[list["OrdenItemModificador"]] = relationship(
        back_populates="item", lazy="selectin", cascade="all, delete-orphan"
    )


class OrdenItemModificador(Base):
    """Snapshot de los modificadores elegidos para un item de orden.

    Guarda nombre y precio al momento de ordenar para que cambios posteriores
    en el catálogo de modificadores no alteren órdenes históricas.
    """

    __tablename__ = "orden_item_modificadores"

    id: Mapped[intpk]
    orden_item_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("orden_items.id", ondelete="CASCADE")
    )
    modificador_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("modificadores.id", ondelete="SET NULL")
    )
    nombre: Mapped[str] = mapped_column(String(100))
    precio_extra: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))

    item: Mapped[OrdenItem] = relationship(back_populates="modificadores")


class DetalleOrden(Base):
    __tablename__ = "detalle_orden"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("ordenes.id", ondelete="CASCADE"))
    producto_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("productos.id"))
    cantidad: Mapped[int] = mapped_column(Integer, default=1)
    precio: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))


class CancelacionItem(Base):
    __tablename__ = "cancelaciones_items"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger)
    producto_id: Mapped[int] = mapped_column(BigInteger)
    mesero_id: Mapped[int] = mapped_column(BigInteger)
    cantidad: Mapped[int] = mapped_column(Integer)
    motivo: Mapped[str] = mapped_column(String(255))
    comentarios: Mapped[str | None] = mapped_column(Text)
    fecha: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)


class HistorialOrden(Base):
    __tablename__ = "historial_ordenes"

    id: Mapped[intpk]
    orden_id: Mapped[int] = mapped_column(BigInteger)
    mesa: Mapped[str] = mapped_column(String(20))
    fecha: Mapped[datetime] = mapped_column(DateTime)
    fecha_completado: Mapped[datetime] = mapped_column(DateTime)
    mesero_id: Mapped[int] = mapped_column(BigInteger)
    mesero_nombre: Mapped[str | None] = mapped_column(String(100))
    num_items: Mapped[int | None] = mapped_column(Integer)
    total: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    subtotal: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    descuento: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    propina: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    metodos_pago: Mapped[Any | None] = mapped_column(JSON)
    metodo_pago: Mapped[str | None] = mapped_column(String(50))
    tiempo_preparacion: Mapped[int | None] = mapped_column(Integer)


class HistorialOrdenesEliminadas(Base):
    __tablename__ = "historial_ordenes_eliminadas"

    id: Mapped[intpk]
    fecha_eliminacion: Mapped[datetime] = mapped_column(DateTime, default=utcnow_naive)
    eliminadas_por: Mapped[str] = mapped_column(String(100))
    cantidad_ordenes: Mapped[int] = mapped_column(Integer, default=0)
    mesas_liberadas: Mapped[int] = mapped_column(Integer, default=0)
    ventas_preservadas: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"))
    motivo: Mapped[str | None] = mapped_column(Text)
    detalle: Mapped[Any | None] = mapped_column(JSON)
