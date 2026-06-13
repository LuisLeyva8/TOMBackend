from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, intpk, utcnow_naive


class RestaurantZone(Base):
    __tablename__ = "restaurant_zones"

    id: Mapped[intpk]
    nombre: Mapped[str] = mapped_column(String(100))
    orden: Mapped[int] = mapped_column(Integer, default=0)
    activa: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, default=utcnow_naive, onupdate=utcnow_naive
    )

    objects: Mapped[list["FloorPlanObject"]] = relationship(
        back_populates="zone", cascade="all, delete-orphan"
    )


class FloorPlanObject(Base):
    """Visual element on a zone's floor plan.

    object_type: 'table' | 'decoration' | 'text' | 'wall'
    shape (tables): 'square' | 'rect' | 'circle' | 'oval'
    For 'table' objects, mesa_id links to the real mesa record.
    Decorations and text have mesa_id = NULL.
    """

    __tablename__ = "floor_plan_objects"

    id: Mapped[intpk]
    zone_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("restaurant_zones.id", ondelete="CASCADE")
    )
    object_type: Mapped[str] = mapped_column(String(30))
    label: Mapped[str | None] = mapped_column(String(200))
    pos_x: Mapped[float] = mapped_column(Float, default=100.0)
    pos_y: Mapped[float] = mapped_column(Float, default=100.0)
    width: Mapped[float] = mapped_column(Float, default=80.0)
    height: Mapped[float] = mapped_column(Float, default=80.0)
    rotation: Mapped[float] = mapped_column(Float, default=0.0)
    shape: Mapped[str | None] = mapped_column(String(30))
    color: Mapped[str | None] = mapped_column(String(30))
    font_size: Mapped[int | None] = mapped_column(Integer)
    z_index: Mapped[int] = mapped_column(Integer, default=1)
    mesa_id: Mapped[int | None] = mapped_column(
        BigInteger, ForeignKey("mesas.id", ondelete="SET NULL")
    )
    extra_props: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime | None] = mapped_column(DateTime, default=utcnow_naive)
    updated_at: Mapped[datetime | None] = mapped_column(
        DateTime, default=utcnow_naive, onupdate=utcnow_naive
    )

    zone: Mapped["RestaurantZone"] = relationship(back_populates="objects")
