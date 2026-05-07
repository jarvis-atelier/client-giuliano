"""Tracking blueprint tests — Lote 7 (Phase 10).

Verifies the post-payment job lifecycle:
  - ServiceJob (Order.service_status + OrderStatusHistory) auto-created on
    Order pagada
  - State machine pendiente -> en_proceso -> finalizado (forward only,
    cannot skip)
  - Taller (assigned + approved) can transition forward; usuario blocked;
    admin can with reason.
  - Reverse transition without reason fails for admin.
  - History event recorded with actor.
  - Permissions on detail view (404 for non-owner non-taller non-admin).
  - Pending taller (not approved) cannot transition.
  - List filter by status works.
"""
from __future__ import annotations

from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.blueprints.checkout.services import process_simulated_payment
from app.blueprints.tracking.services import (
    TrackingError,
    create_job_for_paid_order,
    transition_job,
)
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Role,
    ServiceStatus,
    UserStatus,
    Workshop,
)


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------


def _make_user(email: str, role: str = "usuario", *, status: UserStatus = UserStatus.ACTIVE, approved: bool = True):
    user = register_user(email=email, password="Secret1234", role=role)
    user.status = status
    if role == "taller" and user.workshop_profile:
        user.workshop_profile.approval_status = (
            ApprovalStatus.APPROVED if approved else ApprovalStatus.PENDING
        )
    if role == "tienda" and user.store_profile:
        user.store_profile.approval_status = (
            ApprovalStatus.APPROVED if approved else ApprovalStatus.PENDING
        )
    if role == "admin":
        from app.models.enums import Role as R

        user.role = R.ADMIN
    _db.session.commit()
    return user


def _make_workshop(taller_user, *, slug: str = "taller-test", nombre: str = "Taller Test") -> Workshop:
    w = Workshop(
        user_id=taller_user.id,
        slug=slug,
        nombre=nombre,
        direccion="Av. Test 100",
        ciudad="Lima",
        lat=Decimal("-12.05"),
        lng=Decimal("-77.04"),
        approved=True,
    )
    _db.session.add(w)
    _db.session.commit()
    return w


def _make_paid_order(user, workshop: Workshop, *, total: Decimal = Decimal("500.00")) -> Order:
    """Create an Order in 'pagada' status with one service item, ready for tracking."""
    order = Order(
        user_id=user.id,
        workshop_id=workshop.id,
        total=total,
        comision=Decimal("0"),
        status=OrderStatus.PAGADA,
        service_status=ServiceStatus.PENDIENTE,
    )
    _db.session.add(order)
    _db.session.flush()
    _db.session.add(
        OrderItem(
            order_id=order.id,
            type=ItemType.SERVICE,
            ref_id=0,
            descripcion="Servicio test",
            qty=1,
            precio_unit=total,
            subtotal=total,
        )
    )
    _db.session.commit()
    return order


def _login(client, email: str, password: str = "Secret1234"):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )


def _make_admin(email: str = "admin@example.com"):
    """Bypass register_user (which doesn't allow admin role) and create directly."""
    from passlib.hash import bcrypt

    from app.models import User

    u = User(
        email=email,
        password_hash=bcrypt.using(rounds=4).hash("Secret1234"),
        role=Role.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
    )
    _db.session.add(u)
    _db.session.commit()
    return u


# ============================================================================
# 1) ServiceJob auto-created on Order pagada
# ============================================================================


def test_create_job_seeds_pendiente_history(app):
    with app.app_context():
        owner = _make_user("owner1@example.com")
        taller_owner = _make_user("taller1@example.com", role="taller")
        workshop = _make_workshop(taller_owner)
        order = _make_paid_order(owner, workshop)

        seeded = create_job_for_paid_order(order, actor_user_id=owner.id)
        assert seeded is True

        history = list(
            _db.session.execute(
                _db.select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id)
            ).scalars()
        )
        assert len(history) == 1
        assert history[0].status == ServiceStatus.PENDIENTE


def test_create_job_is_idempotent(app):
    with app.app_context():
        owner = _make_user("owner-idem@example.com")
        taller_owner = _make_user("taller-idem@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller-idem")
        order = _make_paid_order(owner, workshop)

        create_job_for_paid_order(order, actor_user_id=owner.id)
        again = create_job_for_paid_order(order, actor_user_id=owner.id)
        assert again is False

        rows = _db.session.execute(
            _db.select(_db.func.count(OrderStatusHistory.id)).where(
                OrderStatusHistory.order_id == order.id
            )
        ).scalar_one()
        assert rows == 1


# ============================================================================
# 2) Forward transition by assigned taller
# ============================================================================


def test_assigned_taller_can_transition_pendiente_to_en_proceso(app):
    with app.app_context():
        owner = _make_user("owner2@example.com")
        taller_owner = _make_user("taller2@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller2")
        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)

        ev = transition_job(
            order=order, actor=taller_owner, to_status=ServiceStatus.EN_PROCESO
        )
        assert ev.status == ServiceStatus.EN_PROCESO
        assert ev.by_user_id == taller_owner.id

        refreshed = _db.session.get(Order, order.id)
        assert refreshed.service_status == ServiceStatus.EN_PROCESO


def test_usuario_cannot_transition(app):
    with app.app_context():
        owner = _make_user("owner3@example.com")
        taller_owner = _make_user("taller3@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller3")
        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)

        with pytest.raises(TrackingError) as exc:
            transition_job(order=order, actor=owner, to_status=ServiceStatus.EN_PROCESO)
        assert exc.value.status_code in (403, 409)


# ============================================================================
# 3) Forward-only state machine (cannot skip)
# ============================================================================


def test_forward_only_cannot_skip_to_finalizado(app):
    with app.app_context():
        owner = _make_user("owner4@example.com")
        taller_owner = _make_user("taller4@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller4")
        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)

        # pendiente -> finalizado is not allowed (must go via en_proceso)
        with pytest.raises(TrackingError) as exc:
            transition_job(order=order, actor=taller_owner, to_status=ServiceStatus.FINALIZADO)
        assert exc.value.status_code in (400, 409)

        # full happy path: pendiente -> en_proceso -> finalizado
        transition_job(order=order, actor=taller_owner, to_status=ServiceStatus.EN_PROCESO)
        ev = transition_job(order=order, actor=taller_owner, to_status=ServiceStatus.FINALIZADO)
        assert ev.status == ServiceStatus.FINALIZADO


# ============================================================================
# 4) Admin reverse transitions require reason
# ============================================================================


def test_admin_reverse_requires_reason(app):
    with app.app_context():
        owner = _make_user("owner5@example.com")
        taller_owner = _make_user("taller5@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller5")
        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)

        # Move forward first.
        transition_job(order=order, actor=taller_owner, to_status=ServiceStatus.EN_PROCESO)

        admin = _make_admin("admin5@example.com")

        # Reverse without reason -> error.
        with pytest.raises(TrackingError):
            transition_job(
                order=order, actor=admin, to_status=ServiceStatus.PENDIENTE, reason=""
            )

        # Reverse with reason -> ok.
        ev = transition_job(
            order=order,
            actor=admin,
            to_status=ServiceStatus.PENDIENTE,
            reason="Cliente pidió revertir",
        )
        assert ev.status == ServiceStatus.PENDIENTE
        assert ev.notes == "Cliente pidió revertir"


# ============================================================================
# 5) /jobs/<id> GET — only owner / taller / admin can view
# ============================================================================


def test_jobs_detail_blocks_non_owner(app, client):
    with app.app_context():
        owner = _make_user("owner6@example.com")
        intruder = _make_user("intruder6@example.com")
        taller_owner = _make_user("taller6@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller6")
        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)
        order_id = order.id

    _login(client, "intruder6@example.com")
    rv = client.get(f"/jobs/{order_id}", follow_redirects=False)
    assert rv.status_code in (403, 404)


# ============================================================================
# 6) Pending taller (not approved) cannot transition
# ============================================================================


def test_pending_taller_cannot_transition(app):
    with app.app_context():
        owner = _make_user("owner7@example.com")
        # Taller assigned but not approved.
        pending_taller = _make_user(
            "taller7-pending@example.com", role="taller", approved=False
        )
        workshop = Workshop(
            user_id=pending_taller.id,
            slug="taller7",
            nombre="Pending Taller",
            direccion="Av. Test 100",
            ciudad="Lima",
            lat=Decimal("-12.05"),
            lng=Decimal("-77.04"),
            approved=False,
        )
        _db.session.add(workshop)
        _db.session.commit()

        order = _make_paid_order(owner, workshop)
        create_job_for_paid_order(order, actor_user_id=owner.id)

        with pytest.raises(TrackingError):
            transition_job(
                order=order,
                actor=pending_taller,
                to_status=ServiceStatus.EN_PROCESO,
            )


# ============================================================================
# 7) /jobs list filter by status works
# ============================================================================


def test_jobs_list_filter_by_status(app, client):
    with app.app_context():
        owner = _make_user("owner8@example.com")
        taller_owner = _make_user("taller8@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller8")
        order_pend = _make_paid_order(owner, workshop, total=Decimal("100.00"))
        order_proc = _make_paid_order(owner, workshop, total=Decimal("200.00"))
        order_proc.service_status = ServiceStatus.EN_PROCESO
        _db.session.commit()

    _login(client, "owner8@example.com")
    rv_all = client.get("/jobs")
    assert rv_all.status_code == 200

    rv_pend = client.get("/jobs?status=pendiente")
    assert rv_pend.status_code == 200
    body = rv_pend.get_data(as_text=True)
    assert "Pendiente" in body or "pendiente" in body.lower()


# ============================================================================
# 8) End-to-end via process_simulated_payment also seeds the job
# ============================================================================


def test_payment_flow_seeds_tracking_history(app):
    """Lote 6 + Lote 7 integration: paying an order auto-creates the job."""
    with app.app_context():
        owner = _make_user("owner-e2e@example.com")
        taller_owner = _make_user("taller-e2e@example.com", role="taller")
        workshop = _make_workshop(taller_owner, slug="taller-e2e")

        # Build an Order in 'creada' state (pre-payment).
        order = Order(
            user_id=owner.id,
            workshop_id=workshop.id,
            total=Decimal("450.00"),
            comision=Decimal("0"),
            status=OrderStatus.CREADA,
            service_status=ServiceStatus.PENDIENTE,
        )
        _db.session.add(order)
        _db.session.flush()
        _db.session.add(
            OrderItem(
                order_id=order.id,
                type=ItemType.SERVICE,
                ref_id=0,
                descripcion="Servicio test",
                qty=1,
                precio_unit=Decimal("450.00"),
                subtotal=Decimal("450.00"),
            )
        )
        _db.session.commit()

        process_simulated_payment(order_id=order.id, usuario=owner)

        history = list(
            _db.session.execute(
                _db.select(OrderStatusHistory).where(OrderStatusHistory.order_id == order.id)
            ).scalars()
        )
        assert len(history) >= 1
        assert history[0].status == ServiceStatus.PENDIENTE
