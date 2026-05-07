"""quote requests: add closed_at

Revision ID: f4b1quoteclosedat
Revises: e2a3workshopextras
Create Date: 2026-05-05 14:00:00.000000

Lote 4 — adds QuoteRequest.closed_at, set when the request transitions to
``cerrada`` (winner accepted) or ``cerrada_por_expiracion`` (CLI cron).
"""
from alembic import op
import sqlalchemy as sa


revision = "f4b1quoteclosedat"
down_revision = "e2a3workshopextras"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("quote_requests", schema=None) as batch_op:
        batch_op.add_column(sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True))


def downgrade():
    with op.batch_alter_table("quote_requests", schema=None) as batch_op:
        batch_op.drop_column("closed_at")
