import enum
from datetime import datetime
from typing import Optional

from sqlalchemy import CheckConstraint, DateTime, Enum, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import TimestampMixin


class ReservationStatus(str, enum.Enum):
    ACTIVE = "active"
    RELEASED = "released"
    CONSUMED = "consumed"


class StockReservation(db.Model, TimestampMixin):
    """Soft-reserve of a Part for an Order with a TTL.

    Available stock = ``Part.stock`` minus sum(qty) of ACTIVE reservations.
    Released by the cron job ``flask cli release-stale-reservations`` once
    ``expires_at`` is in the past, OR explicitly when the user removes a part
    from the Order. Consumed only when payment confirms in Lote 6 (and at that
    point the actual ``Part.stock`` is decremented).
    """

    __tablename__ = "stock_reservations"

    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(
        ForeignKey("parts.id", ondelete="CASCADE"), nullable=False
    )
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    token: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[ReservationStatus] = mapped_column(
        Enum(ReservationStatus, native_enum=False, length=20),
        default=ReservationStatus.ACTIVE,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint("qty > 0", name="ck_stock_reservation_qty_positive"),
        Index("ix_stock_reservation_part_expires", "part_id", "expires_at"),
        Index("ix_stock_reservation_order", "order_id"),
        Index("ix_stock_reservation_token", "token"),
        Index("ix_stock_reservation_status", "status"),
    )
