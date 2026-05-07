"""Tests for the seed loader (Lote 10).

Verifies the JSON seed files are loadable, the loader is idempotent, and the
demo branch builds the expected sample state.
"""
from __future__ import annotations

from pathlib import Path

import pytest

from app.extensions import db
from app.models import (
    OrderStatus,
    Part,
    QuoteRequest,
    Role,
    Service,
    ServiceStatus,
    Store,
    User,
    UserStatus,
    Vehicle,
    Workshop,
)
from app.seed import run_seed


def test_seed_creates_admin_users_workshops_and_parts(app):
    counts = run_seed()
    # Admin + 6 usuarios (5 demo + 1 simple "usuario@usuario.com") + 21 talleres
    # (20 reales + 1 simple "taller@taller.com") + 1 default tienda + 50 parts.
    assert counts["user.admin"] == 1
    assert counts["user.usuarios"] == 6
    assert counts["workshop.talleres"] == 21
    assert counts["part.tienda"] == 1
    assert counts["part.parts"] == 50

    # Spot checks on the actual rows.
    admin = db.session.execute(
        db.select(User).where(User.role == Role.ADMIN)
    ).scalar_one_or_none()
    assert admin is not None and admin.email == "admin@admin.com"
    assert admin.status == UserStatus.ACTIVE

    talleres = list(
        db.session.execute(
            db.select(Workshop).where(Workshop.approved == True)  # noqa: E712
        ).scalars()
    )
    assert len(talleres) == 21
    assert all(t.ciudad in {"Lima", "Callao"} for t in talleres)

    services = list(db.session.execute(db.select(Service)).scalars())
    assert len(services) >= 10  # service catalog
    assert {s.codigo for s in services} >= {"frenos", "aceite", "diagnostico"}

    parts = list(db.session.execute(db.select(Part)).scalars())
    assert len(parts) == 50
    # Realistic Spanish names + brands.
    assert any("filtro" in (p.nombre or "").lower() for p in parts)
    assert any("freno" in (p.nombre or "").lower() for p in parts)


def test_seed_is_idempotent(app):
    first = run_seed()
    second = run_seed()
    assert first["user.admin"] == 1
    # On the second run the upserts return 0 created.
    assert second["user.admin"] == 0
    assert second["user.usuarios"] == 0
    assert second["workshop.talleres"] == 0
    assert second["part.parts"] == 0


def test_seed_demo_creates_sample_quotes_and_paid_order(app):
    counts = run_seed(demo=True)
    assert counts.get("demo.requests") == 5
    assert counts.get("demo.responses") >= 10  # 2-3 per request
    assert counts.get("demo.orders") == 1

    requests = list(db.session.execute(db.select(QuoteRequest)).scalars())
    assert len(requests) == 5

    # The demo paid order is in pagada + finalizado state for tracking demo.
    from app.models import Order

    order = db.session.execute(
        db.select(Order).where(Order.status == OrderStatus.PAGADA)
    ).scalar_one_or_none()
    assert order is not None
    assert order.service_status == ServiceStatus.FINALIZADO
