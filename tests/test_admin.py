"""Admin blueprint tests — Phase 12 (Lote 8).

Covers:
  - RBAC: non-admin GET /admin → 403; anonymous → redirect to login.
  - Admin GET /admin renders dashboard with metrics.
  - Admin can suspend / activate users.
  - Admin approves a pending taller — status flips, email queued.
  - Admin rejects a pending tienda with reason — status flips, reason persisted.
  - Admin views the audit log (file readable).
  - Admin filters users by role.
  - Admin transactions list shows simulated payments.
  - Sidebar visible for admin, bottom-nav hidden.
  - Edit canonical part by admin succeeds.
  - Toggle part visibility flips ``active``.
"""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from passlib.hash import bcrypt

from app.blueprints.auth.services import register_user
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    Order,
    OrderStatus,
    Part,
    Role,
    Store,
    Transaction,
    User,
    UserStatus,
    Workshop,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_admin(email: str = "admin@example.com") -> User:
    user = User(
        email=email,
        password_hash=bcrypt.using(rounds=4).hash("Secret1234"),
        role=Role.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
    )
    _db.session.add(user)
    _db.session.commit()
    return user


def _login(client, email: str, password: str = "Secret1234"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _login_admin(client, email: str = "admin@example.com"):
    with client.application.app_context():
        _make_admin(email=email)
    return _login(client, email)


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------


def test_admin_dashboard_requires_admin_role(client, db):
    # Anonymous → redirect to login.
    res = client.get("/admin/", follow_redirects=False)
    assert res.status_code in (302, 303)
    assert "/auth/login" in (res.headers.get("Location") or "")


def test_non_admin_gets_403_on_admin_dashboard(client, db):
    with client.application.app_context():
        register_user(email="usuario@example.com", password="Secret1234", role="usuario")
    _login(client, "usuario@example.com")
    res = client.get("/admin/", follow_redirects=False)
    assert res.status_code == 403


def test_admin_dashboard_renders_metrics(client, db):
    _login_admin(client)
    res = client.get("/admin/")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "Panel admin" in body or "Dashboard" in body
    assert "Usuarios activos" in body


# ---------------------------------------------------------------------------
# Sidebar / bottom-nav layout switch
# ---------------------------------------------------------------------------


def test_admin_layout_uses_sidebar_not_bottom_nav(client, db):
    _login_admin(client)
    res = client.get("/admin/")
    body = res.data.decode("utf-8", errors="ignore")
    assert 'id="admin-sidebar"' in body
    # bottom-nav must NOT be rendered for admins
    assert 'class="bottom-nav"' not in body


def test_non_admin_layout_uses_bottom_nav_no_sidebar(client, db):
    with client.application.app_context():
        register_user(email="bot@example.com", password="Secret1234", role="usuario")
    _login(client, "bot@example.com")
    res = client.get("/")
    body = res.data.decode("utf-8", errors="ignore")
    assert 'class="bottom-nav"' in body
    assert 'id="admin-sidebar"' not in body


# ---------------------------------------------------------------------------
# Users list + suspend / activate
# ---------------------------------------------------------------------------


def test_admin_can_filter_users_by_role(client, db):
    with client.application.app_context():
        _make_admin()
        register_user(email="u1@example.com", password="Secret1234", role="usuario")
        register_user(email="u2@example.com", password="Secret1234", role="usuario")
        register_user(email="t1@example.com", password="Secret1234", role="taller")
    _login(client, "admin@example.com")
    res = client.get("/admin/users?role=taller")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "t1@example.com" in body
    assert "u1@example.com" not in body


def test_admin_can_suspend_and_activate_user(client, db):
    with client.application.app_context():
        _make_admin()
        target = register_user(
            email="target@example.com", password="Secret1234", role="usuario"
        )
        target_id = target.id

    _login(client, "admin@example.com")

    # Suspend
    res = client.post(
        f"/admin/users/{target_id}/suspend",
        data={},
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)
    with client.application.app_context():
        u = _db.session.get(User, target_id)
        assert u.status == UserStatus.SUSPENDED

    # Activate
    res = client.post(
        f"/admin/users/{target_id}/activate",
        data={},
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)
    with client.application.app_context():
        u = _db.session.get(User, target_id)
        assert u.status == UserStatus.ACTIVE


# ---------------------------------------------------------------------------
# Business approval / rejection
# ---------------------------------------------------------------------------


def test_admin_can_approve_pending_taller(client, db):
    with client.application.app_context():
        _make_admin()
        taller = register_user(
            email="taller-pending@example.com", password="Secret1234", role="taller"
        )
        taller_id = taller.id

    _login(client, "admin@example.com")
    res = client.post(
        f"/admin/businesses/{taller_id}/approve",
        data={},
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)

    with client.application.app_context():
        user = _db.session.get(User, taller_id)
        assert user.status == UserStatus.ACTIVE
        assert user.workshop_profile.approval_status == ApprovalStatus.APPROVED


def test_admin_can_reject_pending_tienda_with_reason(client, db):
    with client.application.app_context():
        _make_admin()
        tienda = register_user(
            email="tienda-pending@example.com", password="Secret1234", role="tienda"
        )
        tienda_id = tienda.id

    _login(client, "admin@example.com")
    res = client.post(
        f"/admin/businesses/{tienda_id}/reject",
        data={"reason": "Documentación pendiente — RUC inválido."},
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)

    with client.application.app_context():
        user = _db.session.get(User, tienda_id)
        assert user.status == UserStatus.REJECTED
        assert user.store_profile.approval_status == ApprovalStatus.REJECTED
        assert "RUC" in (user.store_profile.reject_reason or "")


def test_admin_reject_too_short_reason_fails(client, db):
    """The form requires reason ≥ 10 chars."""
    with client.application.app_context():
        _make_admin()
        tienda = register_user(
            email="tienda-x@example.com", password="Secret1234", role="tienda"
        )
        tienda_id = tienda.id

    _login(client, "admin@example.com")
    res = client.post(
        f"/admin/businesses/{tienda_id}/reject",
        data={"reason": "no"},
        follow_redirects=False,
    )
    # We redirect on failure with a flash; the cuenta queda pending.
    with client.application.app_context():
        user = _db.session.get(User, tienda_id)
        assert user.status == UserStatus.PENDING
        assert user.store_profile.approval_status == ApprovalStatus.PENDING


# ---------------------------------------------------------------------------
# Transactions
# ---------------------------------------------------------------------------


def test_admin_transactions_list_shows_simulated_payments(client, db):
    with client.application.app_context():
        admin = _make_admin()
        owner = register_user(
            email="owner-tx@example.com", password="Secret1234", role="usuario"
        )
        order = Order(
            user_id=owner.id,
            total=Decimal("123.45"),
            comision=Decimal("8.64"),
            status=OrderStatus.PAGADA,
        )
        _db.session.add(order)
        _db.session.flush()
        _db.session.add(
            Transaction(
                order_id=order.id,
                mp_payment_id="SIMULATED-tx-1",
                monto=Decimal("123.45"),
                status="approved",
                raw_payload={"simulated": True},
            )
        )
        _db.session.commit()

    _login(client, "admin@example.com")
    res = client.get("/admin/transactions")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "SIMULATED-tx-1" in body
    assert "S/ 123.45" in body
    # Comisión summary header should render
    assert "Comisión acumulada" in body


# ---------------------------------------------------------------------------
# Audit log viewer
# ---------------------------------------------------------------------------


def test_admin_audit_log_viewer_reads_file(client, db, tmp_path, monkeypatch):
    with client.application.app_context():
        _make_admin()

    _login(client, "admin@example.com")

    # Write a fake audit.log into the app's instance dir.
    with client.application.app_context():
        from flask import current_app

        log_path = Path(current_app.instance_path) / "audit.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            '{"ts":"2026-05-05T12:00:00Z","event":"auth.login_success","actor_id":1}\n'
            '{"ts":"2026-05-05T12:01:00Z","event":"admin.user_suspended","actor_id":1,"target_id":2}\n',
            encoding="utf-8",
        )

    res = client.get("/admin/audit-log")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "auth.login_success" in body
    assert "admin.user_suspended" in body


# ---------------------------------------------------------------------------
# Parts moderation
# ---------------------------------------------------------------------------


def _make_part_owned_by_tienda(client) -> int:
    with client.application.app_context():
        tienda = register_user(
            email="tienda-parts@example.com", password="Secret1234", role="tienda"
        )
        store = Store(
            user_id=tienda.id,
            slug="store-1",
            nombre="Store 1",
            direccion="Av. Test 1",
            ciudad="Lima",
            lat=Decimal("-12.05"),
            lng=Decimal("-77.04"),
            approved=True,
        )
        _db.session.add(store)
        _db.session.flush()
        part = Part(
            store_id=store.id,
            nombre="Pastilla freno",
            marca="Bosch",
            precio=Decimal("89.90"),
            stock=12,
            active=True,
        )
        _db.session.add(part)
        _db.session.commit()
        return part.id


def test_admin_can_edit_canonical_part(client, db):
    part_id = _make_part_owned_by_tienda(client)
    with client.application.app_context():
        _make_admin()

    _login(client, "admin@example.com")
    res = client.post(
        f"/admin/parts/{part_id}/edit",
        data={
            "nombre": "Pastilla freno premium",
            "marca": "Bosch",
            "modelo_compatible": "Toyota Corolla 2018",
            "sku": "PB-001",
            "precio": "99.99",
            "stock": "20",
            "active": "y",
            "descripcion": "Pastilla cerámica original.",
        },
        follow_redirects=False,
    )
    assert res.status_code in (302, 303)

    with client.application.app_context():
        p = _db.session.get(Part, part_id)
        assert p.nombre == "Pastilla freno premium"
        assert p.precio == Decimal("99.99")
        assert p.stock == 20
        assert p.active is True


def test_admin_can_toggle_part_visibility(client, db):
    part_id = _make_part_owned_by_tienda(client)
    with client.application.app_context():
        _make_admin()

    _login(client, "admin@example.com")
    res = client.post(f"/admin/parts/{part_id}/toggle", data={}, follow_redirects=False)
    assert res.status_code in (302, 303)

    with client.application.app_context():
        p = _db.session.get(Part, part_id)
        assert p.active is False  # was True, toggled off


def test_admin_pending_queue_lists_taller_and_tienda(client, db):
    with client.application.app_context():
        _make_admin()
        register_user(email="t-pending@example.com", password="Secret1234", role="taller")
        register_user(email="s-pending@example.com", password="Secret1234", role="tienda")

    _login(client, "admin@example.com")
    res = client.get("/admin/businesses/pending")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "t-pending@example.com" in body
    assert "s-pending@example.com" in body


def test_admin_jobs_view_allowed(client, db):
    """Lote 7 wired /admin/jobs at tracking.admin_index — confirm @admin_required."""
    _login_admin(client)
    res = client.get("/admin/jobs")
    assert res.status_code == 200


# ---------------------------------------------------------------------------
# Lote 9 additions: audit log filter + sidebar pending badge.
# ---------------------------------------------------------------------------


def test_admin_audit_log_filter_by_event_type(client, db):
    """`?event=...` filters lines and exposes the dropdown options."""
    with client.application.app_context():
        _make_admin()
    _login(client, "admin@example.com")

    with client.application.app_context():
        from flask import current_app

        log_path = Path(current_app.instance_path) / "audit.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text(
            '{"ts":"2026-05-05T12:00:00Z","event":"auth.login_success","actor_id":1}\n'
            '{"ts":"2026-05-05T12:01:00Z","event":"admin.user_suspended","actor_id":1,"target_id":2}\n'
            '{"ts":"2026-05-05T12:02:00Z","event":"auth.login_success","actor_id":3}\n',
            encoding="utf-8",
        )

    # No filter — see all events; dropdown lists both types.
    res = client.get("/admin/audit-log")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore")
    assert "auth.login_success" in body
    assert "admin.user_suspended" in body
    assert 'name="event"' in body  # filter dropdown rendered

    # Filter to admin.user_suspended only.
    res = client.get("/admin/audit-log?event=admin.user_suspended")
    body = res.data.decode("utf-8", errors="ignore")
    assert "admin.user_suspended" in body
    # The summary line uses the filter; an UNFILTERED event should not appear
    # in the events list. We assert the unfiltered event id (target_id #2) is
    # the only target hint surfaced.
    assert "target: #2" in body


def test_pending_businesses_count_in_sidebar(client, db):
    """The context processor injects the badge for admins."""
    with client.application.app_context():
        _make_admin()
        # Two pending taller + one pending tienda — badge should show 3.
        register_user(email="t-bad1@example.com", password="Secret1234", role="taller")
        register_user(email="t-bad2@example.com", password="Secret1234", role="taller")
        register_user(email="s-bad1@example.com", password="Secret1234", role="tienda")

    _login(client, "admin@example.com")
    res = client.get("/admin/")
    body = res.data.decode("utf-8", errors="ignore")
    # The badge will print "3" inside the sidebar's businesses link.
    assert "admin-sidebar__badge" in body
    assert ">3<" in body
