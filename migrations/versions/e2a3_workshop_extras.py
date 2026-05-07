"""workshop extras: barrio + banner_path

Revision ID: e2a3workshopextras
Revises: d1f5fts5parts
Create Date: 2026-05-05 12:30:00.000000

Lote 3 — adds Workshop fields required by the WorkshopProfileForm
(barrio, banner_path) using batch_alter_table for SQLite compatibility.
"""
from alembic import op
import sqlalchemy as sa


revision = "e2a3workshopextras"
down_revision = "d1f5fts5parts"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("workshops", schema=None) as batch_op:
        batch_op.add_column(sa.Column("barrio", sa.String(length=120), nullable=True))
        batch_op.add_column(sa.Column("banner_path", sa.String(length=255), nullable=True))


def downgrade():
    with op.batch_alter_table("workshops", schema=None) as batch_op:
        batch_op.drop_column("banner_path")
        batch_op.drop_column("barrio")
