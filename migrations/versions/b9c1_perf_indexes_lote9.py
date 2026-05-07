"""perf indexes (Lote 9)

Revision ID: b9c1perfidxlote9
Revises: a7c2partslote5
Create Date: 2026-05-05 14:30:00.000000

Adds compound / sort indexes used by the most common listings:

  - ``ix_orders_user_status_created``        — user job timeline
  - ``ix_quote_requests_user_status``        — usuario QR listing (already present
                                               as ix_qr_user_status; we add a
                                               ``created_at`` covering variant)
  - ``ix_notification_log_created``          — retention purge tail-scan

The Workshop ``ix_workshops_geo`` (lat, lng) is verified — no change.
"""
from alembic import op
import sqlalchemy as sa


revision = "b9c1perfidxlote9"
down_revision = "a7c2partslote5"
branch_labels = None
depends_on = None


def upgrade():
    # Order: cover user listings ordered by created_at desc.
    with op.batch_alter_table("orders", schema=None) as batch_op:
        batch_op.create_index(
            "ix_orders_user_status_created",
            ["user_id", "status", "created_at"],
            unique=False,
        )

    # QuoteRequest: cover usuario listings sorted by created_at desc.
    with op.batch_alter_table("quote_requests", schema=None) as batch_op:
        batch_op.create_index(
            "ix_qr_user_status_created",
            ["user_id", "status", "created_at"],
            unique=False,
        )

    # NotificationLog: retention purge scans by created_at.
    with op.batch_alter_table("notification_log", schema=None) as batch_op:
        batch_op.create_index(
            "ix_notification_log_created",
            ["created_at"],
            unique=False,
        )


def downgrade():
    with op.batch_alter_table("notification_log", schema=None) as batch_op:
        batch_op.drop_index("ix_notification_log_created")
    with op.batch_alter_table("quote_requests", schema=None) as batch_op:
        batch_op.drop_index("ix_qr_user_status_created")
    with op.batch_alter_table("orders", schema=None) as batch_op:
        batch_op.drop_index("ix_orders_user_status_created")
