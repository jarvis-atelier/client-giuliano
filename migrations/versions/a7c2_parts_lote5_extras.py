"""parts lote5 extras + reservation status/token

Revision ID: a7c2partslote5
Revises: f4b1quoteclosedat
Create Date: 2026-05-05 12:00:00.000000

Adds the catalog/listing extras to ``parts`` (codigo_oem, anio_compat_min/max,
dias_entrega, observaciones) and the ``token`` + ``status`` columns on
``stock_reservations`` so the soft-reserve flow can issue cancellable tokens
and the cleanup CLI can mark expired rows as ``released``.
"""
from alembic import op
import sqlalchemy as sa


revision = "a7c2partslote5"
down_revision = "f4b1quoteclosedat"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("parts", schema=None) as batch_op:
        batch_op.add_column(sa.Column("codigo_oem", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("anio_compat_min", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("anio_compat_max", sa.Integer(), nullable=True))
        batch_op.add_column(
            sa.Column("dias_entrega", sa.Integer(), nullable=False, server_default="3")
        )
        batch_op.add_column(sa.Column("observaciones", sa.Text(), nullable=True))
        batch_op.create_check_constraint(
            "ck_part_dias_entrega_non_negative", "dias_entrega >= 0"
        )

    with op.batch_alter_table("stock_reservations", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("token", sa.String(length=64), nullable=False, server_default="")
        )
        batch_op.add_column(
            sa.Column(
                "status",
                sa.Enum(
                    "ACTIVE",
                    "RELEASED",
                    "CONSUMED",
                    name="reservationstatus",
                    native_enum=False,
                    length=20,
                ),
                nullable=False,
                server_default="active",
            )
        )
        batch_op.create_index(
            "ix_stock_reservation_token", ["token"], unique=False
        )
        batch_op.create_index(
            "ix_stock_reservation_status", ["status"], unique=False
        )


def downgrade():
    with op.batch_alter_table("stock_reservations", schema=None) as batch_op:
        batch_op.drop_index("ix_stock_reservation_status")
        batch_op.drop_index("ix_stock_reservation_token")
        batch_op.drop_column("status")
        batch_op.drop_column("token")

    with op.batch_alter_table("parts", schema=None) as batch_op:
        batch_op.drop_constraint("ck_part_dias_entrega_non_negative", type_="check")
        batch_op.drop_column("observaciones")
        batch_op.drop_column("dias_entrega")
        batch_op.drop_column("anio_compat_max")
        batch_op.drop_column("anio_compat_min")
        batch_op.drop_column("codigo_oem")
