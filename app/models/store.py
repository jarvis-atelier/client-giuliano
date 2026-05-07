from decimal import Decimal
from typing import Optional

from sqlalchemy import Boolean, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import SlugMixin, TimestampMixin


class Store(db.Model, TimestampMixin, SlugMixin):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(160), nullable=False)
    cuit: Mapped[Optional[str]] = mapped_column(String(20))
    direccion: Mapped[str] = mapped_column(String(255), nullable=False)
    ciudad: Mapped[str] = mapped_column(String(120), nullable=False)
    lat: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    lng: Mapped[Decimal] = mapped_column(Numeric(10, 7), nullable=False)
    telefono: Mapped[Optional[str]] = mapped_column(String(40))
    email: Mapped[Optional[str]] = mapped_column(String(254))
    web: Mapped[Optional[str]] = mapped_column(String(255))
    horario_json: Mapped[Optional[str]] = mapped_column(Text)
    descripcion: Mapped[Optional[str]] = mapped_column(Text)
    logo_path: Mapped[Optional[str]] = mapped_column(String(255))
    approved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    parts = relationship("Part", back_populates="store", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_stores_geo", "lat", "lng"),
        Index("ix_stores_approved", "approved"),
    )
