"""Checkout blueprint tests — Lote 6 SIMPLIFIED (Phase 9): SIMULATED payment.

This lote is the mock-checkout for Perú PMV. There is NO real gateway,
NO webhook receiver, NO signature verification. The flow is:

  GET  /checkout/<order_id>                  review page
  POST /checkout/<order_id>/pay-simulated    atomic stock+reservation+order flip
  GET  /checkout/<order_id>/success          success page

Coverage targets per Lote 6 SIMPLIFIED charter:
  - Order owner can see review; foreign user 403/404
  - status creada -> pay-simulated succeeds; status pagada -> 409
  - pay-simulated decrements Part.stock by qty for each part item
  - pay-simulated marks StockReservation.status as CONSUMED
  - pay-simulated creates Transaction with mp_payment_id starting with SIMULATED-
  - pay-simulated computes commission = total * COMMISSION_PCT
  - atomic rollback: simulated mid-tx error -> Order remains creada, no Transaction,
    no stock change, no reservation consumed
  - Success page renders order summary
  - CSRF: pay-simulated requires CSRF token (no longer exempt)
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.blueprints.checkout.services import (
    CheckoutServiceError,
    process_simulated_payment,
)
from app.blueprints.parts.services import add_part_to_order, create_listing
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    Part,
    ReservationStatus,
    Role,
    StockReservation,
    Store,
    Transaction,
    UserStatus,
)


# ----------------------------------------------------------------------------
# Helpers (mirrored from tests/test_parts.py for self-containment)
# ----------------------------------------------------------------------------


def _make_user(email: str, role: str = "usuario", *, status: UserStatus = UserStatus.ACTIVE):
    user = register_user(email=email, password="Secret1234", role=role)
    user.status = status
    if role == "tienda" and user.store_profile and status == UserStatus.ACTIVE:
        user.store_profile.approval_status = ApprovalStatus.APPROVED
    if role == "taller" and user.workshop_profile and status == UserStatus.ACTIVE:
        user.workshop_profile.approval_status = ApprovalStatus.APPROVED
    _db.session.commit()
    return user


def _make_store(slug: str, nombre: str, *, approved: bool = True) -> Store:
    user = _make_user(f"tienda-{slug}@example.com", role="tienda")
    store = Store(
        user_id=user.id,
        slug=slug,
        nombre=nombre,
        direccion="Av. Test 100",
        ciudad="Lima",
        lat=Decimal("-12.05"),
        lng=Decimal("-77.04"),
        approved=approved,
    )
    _db.session.add(store)
    _db.session.commit()
    return store


def _make_part(store: Store, **overrides) -> Part:
    data = {
        "nombre": "Pastillas de freno",
        "marca": "Bosch",
        "modelo_compatible": "Toyota Corolla",
        "precio": Decimal("250.00"),
        "stock": 5,
        "dias_entrega": 3,
        "active": True,
    }
    data.update(overrides)
    return create_listing(store=store, data=data)


def _make_order(user_id: int) -> Order:
    """Mint a bare Order in 'creada'. Total is recomputed when items are added."""
    order = Order(
        user_id=user_id,
        total=Decimal("0"),
        comision=Decimal("0"),
        status=OrderStatus.CREADA,
    )
    _db.session.add(order)
    _db.session.commit()
    return order


def _make_service_item(order: Order, *, descripcion: str, precio: Decimal) -> OrderItem:
    """Append a service-type OrderItem and recompute the order total."""
    item = OrderItem(
        order_id=order.id,
        type=ItemType.SERVICE,
        ref_id=0,
        descripcion=descripcion,
        qty=1,
        precio_unit=precio,
        subtotal=precio,
    )
    _db.session.add(item)
    order.total = (Decimal(str(order.total or 0)) + precio).quantize(Decimal("0.01"))
    _db.session.commit()
    return item


def _ensure_fts(app):
    """Re-create FTS5 virtual table for tests (mirrors test_parts._ensure_fts)."""
    with app.app_context():
        _db.session.execute(_db.text("DROP TABLE IF EXISTS parts_fts"))
        _db.session.execute(
            _db.text(
                "CREATE VIRTUAL TABLE parts_fts USING fts5("
                "nombre, marca, modelo_compatible, sku, "
                "content='parts', content_rowid='id', "
                "tokenize='unicode61 remove_diacritics 2')"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_ai AFTER INSERT ON parts BEGIN "
                "INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES (new.id, new.nombre, COALESCE(new.marca,''), "
                "COALESCE(new.modelo_compatible,''), COALESCE(new.sku,'')); END;"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_ad AFTER DELETE ON parts BEGIN "
                "INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), "
                "COALESCE(old.modelo_compatible,''), COALESCE(old.sku,'')); END;"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_au AFTER UPDATE ON parts BEGIN "
                "INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), "
                "COALESCE(old.modelo_compatible,''), COALESCE(old.sku,'')); "
                "INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES (new.id, new.nombre, COALESCE(new.marca,''), "
                "COALESCE(new.modelo_compatible,''), COALESCE(new.sku,'')); END;"
            )
        )
        _db.session.commit()


def _login(client, email: str, password: str = "Secret1234"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


# ============================================================================
# 1) Permission — owner only
# ============================================================================


def test_owner_can_see_review_page(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("owner@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Cambio de pastillas", precio=Decimal("500.00"))
        order_id = order.id

    _login(client, "owner@example.com")
    rv = client.get(f"/checkout/{order_id}")
    assert rv.status_code == 200
    body = rv.get_data(as_text=True)
    assert "Pagar" in body
    assert "S/" in body
    assert "PMV" in body  # disclaimer visible


def test_foreign_user_cannot_see_review_page(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("real-owner@example.com")
        intruder = _make_user("intruder@example.com")
        order = _make_order(owner.id)
        order_id = order.id

    _login(client, "intruder@example.com")
    rv = client.get(f"/checkout/{order_id}", follow_redirects=False)
    assert rv.status_code in (403, 404)


# ============================================================================
# 2) Status transitions
# ============================================================================


def test_pay_simulated_succeeds_for_creada(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("paid1@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Servicio", precio=Decimal("1000.00"))
        order_id = order.id

    _login(client, "paid1@example.com")
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    # Redirect to success on happy path.
    assert rv.status_code == 302
    assert "/success" in rv.headers.get("Location", "")

    with app.app_context():
        refreshed = _db.session.get(Order, order_id)
        assert refreshed.status == OrderStatus.PAGADA
        assert refreshed.paid_at is not None
        assert refreshed.mp_payment_id is not None
        assert refreshed.mp_payment_id.startswith("SIMULATED-")


def test_pay_simulated_rejects_already_paid_order(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("doublepaid@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Servicio", precio=Decimal("1000.00"))
        order_id = order.id

        # First payment via the service directly to set PAGADA.
        process_simulated_payment(order_id=order.id, usuario=owner)

        # Re-attempt via the service should raise 409.
        owner2 = _db.session.get(type(owner), owner.id)
        with pytest.raises(CheckoutServiceError) as exc:
            process_simulated_payment(order_id=order.id, usuario=owner2)
        assert exc.value.status_code == 409


# ============================================================================
# 3) Stock decrement + reservation consume
# ============================================================================


def test_pay_simulated_decrements_part_stock_by_qty(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("buyer@example.com")
        store = _make_store("dec", "Decrement Store")
        part = _make_part(store, stock=5)
        part_id = part.id

        order = _make_order(owner.id)
        add_part_to_order(user_id=owner.id, order=order, part=part, quantity=2)
        order_id = order.id

    _login(client, "buyer@example.com")
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    assert rv.status_code == 302

    with app.app_context():
        refreshed = _db.session.get(Part, part_id)
        # Started at 5, qty=2 was added, after pay stock should be 3.
        assert refreshed.stock == 3


def test_pay_simulated_marks_reservation_consumed(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("rescons@example.com")
        store = _make_store("rsv", "Rsv Store")
        part = _make_part(store, stock=4)
        order = _make_order(owner.id)
        add_part_to_order(user_id=owner.id, order=order, part=part, quantity=1)
        order_id = order.id

        # Sanity: there's an ACTIVE reservation.
        active = _db.session.execute(
            _db.select(StockReservation).where(StockReservation.order_id == order.id)
        ).scalars().first()
        assert active is not None
        assert active.status == ReservationStatus.ACTIVE
        reservation_id = active.id

    _login(client, "rescons@example.com")
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    assert rv.status_code == 302

    with app.app_context():
        r = _db.session.get(StockReservation, reservation_id)
        assert r.status == ReservationStatus.CONSUMED


# ============================================================================
# 4) Transaction record
# ============================================================================


def test_pay_simulated_creates_transaction_with_simulated_prefix(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("tx@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Servicio", precio=Decimal("750.00"))
        order_id = order.id

    _login(client, "tx@example.com")
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    assert rv.status_code == 302

    with app.app_context():
        tx = _db.session.execute(
            _db.select(Transaction).where(Transaction.order_id == order_id)
        ).scalars().first()
        assert tx is not None
        assert tx.mp_payment_id.startswith("SIMULATED-")
        assert tx.status == "approved"
        assert tx.monto == Decimal("750.00")
        assert tx.raw_payload is not None
        assert tx.raw_payload.get("simulated") is True


# ============================================================================
# 5) Commission math
# ============================================================================


def test_pay_simulated_computes_commission_at_pct(app, client):
    """COMMISSION_PCT defaults to 0.07 — 7% of total."""
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("comm@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Servicio", precio=Decimal("1000.00"))
        order_id = order.id

    _login(client, "comm@example.com")
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    assert rv.status_code == 302

    with app.app_context():
        refreshed = _db.session.get(Order, order_id)
        # 1000 * 0.07 = 70.00
        assert refreshed.comision == Decimal("70.00")


# ============================================================================
# 6) Atomic rollback
# ============================================================================


def test_atomic_rollback_on_mid_tx_error_keeps_order_creada(app, monkeypatch):
    """If an exception fires inside the SAVEPOINT, nothing must persist."""
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("rollback@example.com")
        store = _make_store("rb", "Rollback Store")
        part = _make_part(store, stock=3)
        part_id = part.id

        order = _make_order(owner.id)
        add_part_to_order(user_id=owner.id, order=order, part=part, quantity=1)
        order_id = order.id

        # Force the inner block to fail by stubbing Transaction's __init__ on
        # this thread to raise. We monkeypatch the class-level reference used
        # in services.process_simulated_payment.
        from app.blueprints.checkout import services as checkout_services

        class _Boom(Exception):
            pass

        def _explode(*args, **kwargs):
            raise _Boom("simulated mid-tx failure")

        monkeypatch.setattr(checkout_services, "Transaction", _explode)

        with pytest.raises(Exception):
            process_simulated_payment(order_id=order_id, usuario=owner)

        # Roll the session for clean re-reads.
        _db.session.rollback()

        # Order is still creada, no Transaction was persisted, stock untouched,
        # reservation still ACTIVE.
        refreshed = _db.session.get(Order, order_id)
        assert refreshed.status == OrderStatus.CREADA
        assert refreshed.paid_at is None

        tx_count = _db.session.execute(
            _db.select(_db.func.count(Transaction.id)).where(
                Transaction.order_id == order_id
            )
        ).scalar_one()
        assert tx_count == 0

        refreshed_part = _db.session.get(Part, part_id)
        assert refreshed_part.stock == 3  # unchanged

        active_reservations = _db.session.execute(
            _db.select(StockReservation).where(
                StockReservation.order_id == order_id,
                StockReservation.status == ReservationStatus.ACTIVE,
            )
        ).scalars().all()
        assert len(active_reservations) == 1


# ============================================================================
# 7) Success page renders summary
# ============================================================================


def test_success_page_renders_order_summary(app, client):
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("succ@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Cambio de aceite", precio=Decimal("500.00"))
        order_id = order.id

    _login(client, "succ@example.com")
    # Pay first.
    rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
    assert rv.status_code == 302

    rv = client.get(f"/checkout/{order_id}/success")
    assert rv.status_code == 200
    body = rv.get_data(as_text=True)
    assert "¡Pago confirmado!" in body
    assert "Cambio de aceite" in body
    assert "S/" in body  # PEN currency rendered
    assert "SIMULATED-" in body  # transaction id displayed


# ============================================================================
# 8) CSRF — checkout no longer exempt
# ============================================================================


def test_pay_simulated_requires_csrf_when_enabled(app, client):
    """With CSRF enabled, pay-simulated must reject submissions without a token.

    The TestConfig disables CSRF globally so we override the flag for this test
    via app.config.
    """
    _ensure_fts(app)
    with app.app_context():
        owner = _make_user("csrf@example.com")
        order = _make_order(owner.id)
        _make_service_item(order, descripcion="Test", precio=Decimal("100.00"))
        order_id = order.id

    _login(client, "csrf@example.com")
    # Flip CSRF on for this client only — the test-app remains otherwise stable.
    app.config["WTF_CSRF_ENABLED"] = True
    try:
        rv = client.post(f"/checkout/{order_id}/pay-simulated", data={}, follow_redirects=False)
        # Without a csrf_token field/header, Flask-WTF rejects the form.
        # The route flashes + redirects to review (302) when validate_on_submit
        # returns False — that's the contract here. Either explicit 400 or
        # redirect-to-review is acceptable. The Order MUST still be CREADA.
        assert rv.status_code in (302, 400)
    finally:
        app.config["WTF_CSRF_ENABLED"] = False

    with app.app_context():
        refreshed = _db.session.get(Order, order_id)
        # CSRF rejection means no payment processed.
        assert refreshed.status == OrderStatus.CREADA
        tx_count = _db.session.execute(
            _db.select(_db.func.count(Transaction.id)).where(
                Transaction.order_id == order_id
            )
        ).scalar_one()
        assert tx_count == 0


# ============================================================================
# 9) Currency filter — PEN format
# ============================================================================


def test_currency_pen_filter_renders_pen_format(app):
    with app.app_context():
        from flask import render_template_string

        rv = render_template_string("{{ 1234.5|currency_pen }}")
        assert rv == "S/ 1,234.50"

        rv = render_template_string("{{ None|currency_pen }}")
        assert rv == "S/ 0.00"
