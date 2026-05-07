from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin


class Part(db.Model, TimestampMixin):
    """A repuesto offered by a tienda.

    Conflates the master catalog and the per-tienda listing into one row (PMV
    pragmatism — we are not a full ecommerce). FTS5 is wired against
    (nombre, marca, modelo_compatible, sku) by the ``parts_fts`` virtual table
    + AI/AU/AD triggers (see migration ``d1f5fts5parts``).
    """

    __tablename__ = "parts"

    id: Mapped[int] = mapped_column(primary_key=True)
    store_id: Mapped[int] = mapped_column(
        ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    marca: Mapped[Optional[str]] = mapped_column(String(120))
    modelo_compatible: Mapped[Optional[str]] = mapped_column(String(255))
    sku: Mapped[Optional[str]] = mapped_column(String(64))
    codigo_oem: Mapped[Optional[str]] = mapped_column(String(64))
    anio_compat_min: Mapped[Optional[int]] = mapped_column(Integer)
    anio_compat_max: Mapped[Optional[int]] = mapped_column(Integer)
    precio: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    stock: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    dias_entrega: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    foto_path: Mapped[Optional[str]] = mapped_column(String(255))
    descripcion: Mapped[Optional[str]] = mapped_column(Text)
    observaciones: Mapped[Optional[str]] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    store = relationship("Store", back_populates="parts")

    __table_args__ = (
        CheckConstraint("precio > 0", name="ck_part_precio_positive"),
        CheckConstraint("stock >= 0", name="ck_part_stock_non_negative"),
        CheckConstraint("dias_entrega >= 0", name="ck_part_dias_entrega_non_negative"),
        UniqueConstraint("store_id", "sku", name="uq_part_store_sku"),
        Index("ix_parts_store_active", "store_id", "active"),
        Index("ix_parts_sku", "sku"),
    )
