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
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import ItemType, OrderStatus, ServiceStatus


class Order(db.Model, TimestampMixin):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    quote_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("quotes.id", ondelete="SET NULL")
    )
    workshop_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("workshops.id", ondelete="SET NULL")
    )
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    comision: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False, default=Decimal("0"))
    status: Mapped[OrderStatus] = mapped_column(
        Enum(OrderStatus, native_enum=False, length=20),
        default=OrderStatus.CREADA,
        nullable=False,
    )
    service_status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, native_enum=False, length=20),
        default=ServiceStatus.PENDIENTE,
        nullable=False,
    )
    mp_preference_id: Mapped[Optional[str]] = mapped_column(String(120))
    mp_payment_id: Mapped[Optional[str]] = mapped_column(String(120))
    paid_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    items = relationship("OrderItem", back_populates="order", cascade="all, delete-orphan")
    history = relationship(
        "OrderStatusHistory", back_populates="order", cascade="all, delete-orphan"
    )

    __table_args__ = (
        CheckConstraint("total >= 0", name="ck_order_total_non_negative"),
        CheckConstraint("comision >= 0 AND comision <= total", name="ck_order_comision_range"),
        Index("ix_orders_user_status", "user_id", "status"),
        Index("ix_orders_mp_payment", "mp_payment_id"),
        # Lote 9 perf — covers user job listing ordered by created_at desc.
        Index("ix_orders_user_status_created", "user_id", "status", "created_at"),
    )


class OrderItem(db.Model, TimestampMixin):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    type: Mapped[ItemType] = mapped_column(
        Enum(ItemType, native_enum=False, length=12), nullable=False
    )
    ref_id: Mapped[int] = mapped_column(Integer, nullable=False)
    descripcion: Mapped[str] = mapped_column(String(255), nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    precio_unit: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)

    order = relationship("Order", back_populates="items")

    __table_args__ = (
        CheckConstraint("qty > 0", name="ck_orderitem_qty_positive"),
        Index("ix_orderitems_order", "order_id"),
    )


class OrderStatusHistory(db.Model, TimestampMixin):
    __tablename__ = "order_status_history"

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(
        ForeignKey("orders.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[ServiceStatus] = mapped_column(
        Enum(ServiceStatus, native_enum=False, length=20), nullable=False
    )
    by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"))
    notes: Mapped[Optional[str]] = mapped_column(Text)

    order = relationship("Order", back_populates="history")

    __table_args__ = (Index("ix_osh_order_created", "order_id", "created_at"),)
