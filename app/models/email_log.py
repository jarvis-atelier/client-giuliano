from typing import Optional

from sqlalchemy import Enum, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.extensions import db
from app.models.base import TimestampMixin
from app.models.enums import EmailStatus


class NotificationLog(db.Model, TimestampMixin):
    __tablename__ = "notification_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(String(80), nullable=False)
    recipient_email: Mapped[str] = mapped_column(String(254), nullable=False)
    subject: Mapped[str] = mapped_column(String(255), nullable=False)
    template: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[EmailStatus] = mapped_column(
        Enum(EmailStatus, native_enum=False, length=20),
        default=EmailStatus.SENT,
        nullable=False,
    )
    error: Mapped[Optional[str]] = mapped_column(Text)

    __table_args__ = (
        Index("ix_notification_log_recipient_created", "recipient_email", "created_at"),
        Index("ix_notification_log_event", "event_type"),
        # Lote 9 perf — retention purge tail-scan on created_at.
        Index("ix_notification_log_created", "created_at"),
    )
