"""fts5 parts virtual table + sync triggers

Revision ID: d1f5fts5parts
Revises: cc8c31be748d
Create Date: 2026-05-05 08:40:00.000000

"""
from alembic import op


revision = "d1f5fts5parts"
down_revision = "cc8c31be748d"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(
        """
        CREATE VIRTUAL TABLE IF NOT EXISTS parts_fts USING fts5(
            nombre,
            marca,
            modelo_compatible,
            sku,
            content='parts',
            content_rowid='id',
            tokenize='unicode61 remove_diacritics 2'
        );
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS parts_ai AFTER INSERT ON parts BEGIN
            INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku)
            VALUES (new.id, new.nombre, COALESCE(new.marca,''), COALESCE(new.modelo_compatible,''), COALESCE(new.sku,''));
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS parts_ad AFTER DELETE ON parts BEGIN
            INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku)
            VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), COALESCE(old.modelo_compatible,''), COALESCE(old.sku,''));
        END;
        """
    )
    op.execute(
        """
        CREATE TRIGGER IF NOT EXISTS parts_au AFTER UPDATE ON parts BEGIN
            INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku)
            VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), COALESCE(old.modelo_compatible,''), COALESCE(old.sku,''));
            INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku)
            VALUES (new.id, new.nombre, COALESCE(new.marca,''), COALESCE(new.modelo_compatible,''), COALESCE(new.sku,''));
        END;
        """
    )


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS parts_au;")
    op.execute("DROP TRIGGER IF EXISTS parts_ad;")
    op.execute("DROP TRIGGER IF EXISTS parts_ai;")
    op.execute("DROP TABLE IF EXISTS parts_fts;")
