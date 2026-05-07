from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import QRStatus, QuoteStatus, Urgencia


class QuoteRequest(db.Model, TimestampMixin):
    __tablename__ = "quote_requests"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="RESTRICT"), nullable=False
    )
    descripcion: Mapped[str] = mapped_column(Text, nullable=False)
    fotos: Mapped[Optional[list]] = mapped_column(JSON)
    urgencia: Mapped[Urgencia] = mapped_column(
        Enum(Urgencia, native_enum=False, length=20),
        default=Urgencia.MEDIA,
        nullable=False,
    )
    ubicacion_lat: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    ubicacion_lng: Mapped[Optional[Decimal]] = mapped_column(Numeric(10, 7))
    status: Mapped[QRStatus] = mapped_column(
        Enum(QRStatus, native_enum=False, length=32),
        default=QRStatus.DRAFT,
        nullable=False,
    )
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    targets = relationship(
        "QuoteRequestTarget", back_populates="request", cascade="all, delete-orphan"
    )
    quotes = relationship("Quote", back_populates="request", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_qr_user_status", "user_id", "status"),
        Index("ix_qr_expires", "expires_at"),
        # Lote 9 perf — usuario QR listing sorted by created_at desc.
        Index("ix_qr_user_status_created", "user_id", "status", "created_at"),
    )


class QuoteRequestTarget(db.Model, TimestampMixin):
    __tablename__ = "quote_request_targets"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("quote_requests.id", ondelete="CASCADE"), nullable=False
    )
    workshop_id: Mapped[int] = mapped_column(
        ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    notified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    viewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    responded_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    request = relationship("QuoteRequest", back_populates="targets")

    __table_args__ = (UniqueConstraint("request_id", "workshop_id", name="uq_qrt_request_workshop"),)


class Quote(db.Model, TimestampMixin):
    __tablename__ = "quotes"

    id: Mapped[int] = mapped_column(primary_key=True)
    request_id: Mapped[int] = mapped_column(
        ForeignKey("quote_requests.id", ondelete="CASCADE"), nullable=False
    )
    workshop_id: Mapped[int] = mapped_column(
        ForeignKey("workshops.id", ondelete="CASCADE"), nullable=False
    )
    precio_estimado: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    descripcion_trabajo: Mapped[str] = mapped_column(Text, nullable=False)
    tiempo_estimado_dias: Mapped[int] = mapped_column(Integer, nullable=False)
    repuestos_sugeridos: Mapped[Optional[list]] = mapped_column(JSON)
    status: Mapped[QuoteStatus] = mapped_column(
        Enum(QuoteStatus, native_enum=False, length=20),
        default=QuoteStatus.ENVIADA,
        nullable=False,
    )
    validity_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    request = relationship("QuoteRequest", back_populates="quotes")

    __table_args__ = (
        UniqueConstraint("request_id", "workshop_id", name="uq_quote_request_workshop"),
        CheckConstraint("precio_estimado > 0", name="ck_quote_precio_positive"),
        CheckConstraint(
            "tiempo_estimado_dias >= 1 AND tiempo_estimado_dias <= 90",
            name="ck_quote_tiempo",
        ),
        Index("ix_quote_request_status", "request_id", "status"),
    )
