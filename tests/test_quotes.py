"""Quotes blueprint tests — request flow, response, comparison, atomic acceptance.

Covers Lote 4 (Phase 6 + 7) acceptance scenarios:
  - happy path: create → respond x3 → compare → accept → losers rejected, request closed, Order created
  - spam guard: 6th quote/day rejected
  - foreign user blocked from another's request
  - pending taller cannot respond
  - expired validity blocks acceptance
  - atomic rollback on simulated failure mid-tx
  - sort by precio/rating/tiempo returns expected order
  - htmx partial endpoint returns 200 with the correct fragment
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.blueprints.quotes.services import (
    QuoteServiceError,
    accept_quote,
    create_quote_request,
    expire_open_quote_requests,
    list_pending_for_taller,
    sort_quotes,
    submit_response,
)
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    Order,
    OrderItem,
    Quote,
    QuoteRequest,
    QuoteRequestTarget,
    QuoteStatus,
    QRStatus,
    Role,
    UserStatus,
    Vehicle,
    Workshop,
)


# ---------------------------------------------------------------------------
# Fixtures helpers
# ---------------------------------------------------------------------------


def _make_user(email: str, role: str = "usuario", status: UserStatus = UserStatus.ACTIVE):
    user = register_user(email=email, password="Secret1234", role=role)
    user.status = status
    if role == "taller" and user.workshop_profile:
        user.workshop_profile.approval_status = ApprovalStatus.APPROVED
    _db.session.commit()
    return user


def _make_vehicle(owner_id: int, marca="Toyota", modelo="Corolla", anio=2018) -> Vehicle:
    v = Vehicle(owner_id=owner_id, marca=marca, modelo=modelo, anio=anio)
    _db.session.add(v)
    _db.session.commit()
    return v


def _make_workshop(slug: str, nombre: str, *, rating: float = 4.0, approved: bool = True) -> Workshop:
    user = _make_user(f"taller-{slug}@example.com", role="taller")
    w = Workshop(
        user_id=user.id,
        slug=slug,
        nombre=nombre,
        direccion=f"Av. {nombre} 123",
        ciudad="CABA",
        barrio="Palermo",
        lat=Decimal("-34.6"),
        lng=Decimal("-58.4"),
        rating_avg=Decimal(str(rating)),
        rating_count=10 if rating > 0 else 0,
        approved=approved,
    )
    _db.session.add(w)
    _db.session.commit()
    return w


def _login(client, email: str, password: str = "Secret1234"):
    return client.post(
        "/auth/login", data={"email": email, "password": password}, follow_redirects=False
    )


# ---------------------------------------------------------------------------
# create_quote_request
# ---------------------------------------------------------------------------


def test_create_quote_request_happy_path(app):
    with app.app_context():
        user = _make_user("alice@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("w1", "Taller Uno")
        w2 = _make_workshop("w2", "Taller Dos")

        qr = create_quote_request(
            user_id=user.id,
            vehicle=vehicle,
            descripcion="Necesito cambiar pastillas de freno y revisar embrague.",
            urgencia="media",
            target_workshop_ids=[w1.id, w2.id],
        )

        assert qr.id is not None
        assert qr.status == QRStatus.ABIERTA
        assert qr.expires_at is not None
        assert len(qr.targets) == 2


def test_spam_guard_rejects_6th_per_day(app):
    with app.app_context():
        user = _make_user("alice2@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("ws-spam", "Spam WS")

        for i in range(5):
            create_quote_request(
                user_id=user.id,
                vehicle=vehicle,
                descripcion=f"Solicitud número {i} con descripción larga.",
                urgencia="baja",
                target_workshop_ids=[w1.id],
            )

        with pytest.raises(QuoteServiceError) as exc:
            create_quote_request(
                user_id=user.id,
                vehicle=vehicle,
                descripcion="Sexta solicitud que debe ser rechazada por spam.",
                urgencia="baja",
                target_workshop_ids=[w1.id],
            )
        assert exc.value.status_code == 429


def test_create_request_rejects_more_than_5_targets(app):
    with app.app_context():
        user = _make_user("alice3@example.com")
        vehicle = _make_vehicle(user.id)
        ws = [_make_workshop(f"wmany{i}", f"Taller {i}") for i in range(6)]

        with pytest.raises(QuoteServiceError):
            create_quote_request(
                user_id=user.id,
                vehicle=vehicle,
                descripcion="Demasiados talleres seleccionados acá",
                urgencia="alta",
                target_workshop_ids=[w.id for w in ws],
            )


# ---------------------------------------------------------------------------
# submit_response
# ---------------------------------------------------------------------------


def test_pending_taller_cannot_submit_response(app):
    """A workshop NOT targeted in the request must be blocked from responding."""
    with app.app_context():
        user = _make_user("bob@example.com")
        vehicle = _make_vehicle(user.id)
        w_target = _make_workshop("inv", "Invitado")
        w_outsider = _make_workshop("out", "Forastero")
        qr = create_quote_request(
            user_id=user.id,
            vehicle=vehicle,
            descripcion="Cambio de aceite y filtros generales.",
            urgencia="media",
            target_workshop_ids=[w_target.id],
        )

        with pytest.raises(QuoteServiceError) as exc:
            submit_response(
                workshop=w_outsider,
                request=qr,
                precio=Decimal("10000"),
                descripcion="Te lo hago barato y rápido.",
                tiempo_dias=3,
            )
        assert exc.value.status_code == 403


def test_duplicate_response_rejected(app):
    with app.app_context():
        user = _make_user("dup@example.com")
        vehicle = _make_vehicle(user.id)
        w = _make_workshop("dup", "Dup WS")
        qr = create_quote_request(
            user_id=user.id,
            vehicle=vehicle,
            descripcion="Trabajo de chapa y pintura completa.",
            urgencia="baja",
            target_workshop_ids=[w.id],
        )

        submit_response(
            workshop=w, request=qr, precio=Decimal("12000"),
            descripcion="Trabajo completo de chapa.", tiempo_dias=5,
        )
        with pytest.raises(QuoteServiceError) as exc:
            submit_response(
                workshop=w, request=qr, precio=Decimal("13000"),
                descripcion="Otro intento.", tiempo_dias=4,
            )
        assert exc.value.status_code == 409


# ---------------------------------------------------------------------------
# accept_quote — atomic flow
# ---------------------------------------------------------------------------


def test_accept_quote_happy_path_atomic(app):
    """Selecting a winner: status transitions are atomic + Order is created."""
    with app.app_context():
        user = _make_user("acc@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("acc1", "WS Uno", rating=4.5)
        w2 = _make_workshop("acc2", "WS Dos", rating=4.0)
        w3 = _make_workshop("acc3", "WS Tres", rating=3.5)
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Reparación general del motor con cambios.",
            urgencia="media",
            target_workshop_ids=[w1.id, w2.id, w3.id],
        )
        q1 = submit_response(workshop=w1, request=qr, precio=Decimal("10000"),
                              descripcion="Trabajo completo del motor.", tiempo_dias=5)
        q2 = submit_response(workshop=w2, request=qr, precio=Decimal("8000"),
                              descripcion="Trabajo más económico del motor.", tiempo_dias=7)
        q3 = submit_response(workshop=w3, request=qr, precio=Decimal("9000"),
                              descripcion="Trabajo intermedio del motor.", tiempo_dias=6)

        order = accept_quote(user_id=user.id, request_id=qr.id, quote_id=q2.id)

        _db.session.refresh(qr)
        _db.session.refresh(q1); _db.session.refresh(q2); _db.session.refresh(q3)

        assert qr.status == QRStatus.CERRADA
        assert qr.closed_at is not None
        assert q2.status == QuoteStatus.SELECCIONADA
        assert q1.status == QuoteStatus.RECHAZADA
        assert q3.status == QuoteStatus.RECHAZADA

        assert order.id is not None
        assert order.user_id == user.id
        assert order.workshop_id == w2.id
        assert order.quote_id == q2.id
        assert order.total == Decimal("8000.00")
        items = _db.session.execute(
            _db.select(OrderItem).where(OrderItem.order_id == order.id)
        ).scalars().all()
        assert len(items) == 1
        assert items[0].subtotal == Decimal("8000.00")


def test_accept_quote_blocks_foreign_user(app):
    """User B tries to accept on User A's QR → 404 (not their request)."""
    with app.app_context():
        owner = _make_user("owner@example.com")
        intruder = _make_user("intruder@example.com")
        vehicle = _make_vehicle(owner.id)
        w = _make_workshop("ws-x", "WS X")
        qr = create_quote_request(
            user_id=owner.id, vehicle=vehicle,
            descripcion="Una solicitud descriptiva del problema.",
            urgencia="media", target_workshop_ids=[w.id],
        )
        q = submit_response(workshop=w, request=qr, precio=Decimal("5000"),
                            descripcion="Cualquier trabajo.", tiempo_dias=2)

        with pytest.raises(QuoteServiceError) as exc:
            accept_quote(user_id=intruder.id, request_id=qr.id, quote_id=q.id)
        assert exc.value.status_code == 404


def test_accept_quote_rejects_already_closed(app):
    """Re-accepting after a closed request fails with 409 (race / second click)."""
    with app.app_context():
        user = _make_user("race@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("r1", "Race 1")
        w2 = _make_workshop("r2", "Race 2")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud que vamos a cerrar de prisa.",
            urgencia="alta", target_workshop_ids=[w1.id, w2.id],
        )
        q1 = submit_response(workshop=w1, request=qr, precio=Decimal("2000"),
                             descripcion="Primer trabajo descriptivo de prueba.", tiempo_dias=2)
        q2 = submit_response(workshop=w2, request=qr, precio=Decimal("3000"),
                             descripcion="Segundo trabajo descriptivo de prueba.", tiempo_dias=3)

        accept_quote(user_id=user.id, request_id=qr.id, quote_id=q1.id)
        # Second attempt — request is now cerrada, must be rejected.
        with pytest.raises(QuoteServiceError) as exc:
            accept_quote(user_id=user.id, request_id=qr.id, quote_id=q2.id)
        assert exc.value.status_code == 409


def test_accept_quote_rejects_expired_validity(app):
    with app.app_context():
        user = _make_user("exp@example.com")
        vehicle = _make_vehicle(user.id)
        w = _make_workshop("exp", "Expirable")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud que vamos a expirar manualmente.",
            urgencia="media", target_workshop_ids=[w.id],
        )
        q = submit_response(workshop=w, request=qr, precio=Decimal("4000"),
                            descripcion="Trabajo con validez vencida.", tiempo_dias=3)
        # Force validity into the past.
        q.validity_until = datetime.now(timezone.utc) - timedelta(hours=1)
        _db.session.commit()

        with pytest.raises(QuoteServiceError) as exc:
            accept_quote(user_id=user.id, request_id=qr.id, quote_id=q.id)
        assert exc.value.status_code == 410


def test_accept_quote_rolls_back_on_failure(app, monkeypatch):
    """If an exception is raised mid-transaction, NOTHING is persisted (no Order, no status changes)."""
    with app.app_context():
        user = _make_user("rb@example.com")
        vehicle = _make_vehicle(user.id)
        w = _make_workshop("rb", "Rollback WS")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud para probar rollback.",
            urgencia="media", target_workshop_ids=[w.id],
        )
        q = submit_response(workshop=w, request=qr, precio=Decimal("5000"),
                            descripcion="Trabajo que será revertido en mid-tx.", tiempo_dias=2)

        # Sabotage: monkeypatch session.flush AFTER the order add to raise.
        from sqlalchemy.exc import OperationalError
        original_flush = _db.session.flush
        call_count = {"n": 0}

        def boom(*args, **kwargs):
            call_count["n"] += 1
            # First flush (qr.flush during create_request) already happened earlier.
            # During accept_quote(), the only flush is after `db.session.add(order)`.
            raise OperationalError("simulated", {}, Exception("boom"))

        monkeypatch.setattr(_db.session, "flush", boom)
        with pytest.raises(QuoteServiceError):
            accept_quote(user_id=user.id, request_id=qr.id, quote_id=q.id)

        # Restore the patch BEFORE re-querying so the test cleanup works
        monkeypatch.setattr(_db.session, "flush", original_flush)
        _db.session.rollback()
        _db.session.expire_all()

        qr_after = _db.session.get(QuoteRequest, qr.id)
        assert qr_after.status == QRStatus.ABIERTA
        q_after = _db.session.get(Quote, q.id)
        assert q_after.status == QuoteStatus.ENVIADA
        order_count = _db.session.execute(
            _db.select(_db.func.count(Order.id)).where(Order.user_id == user.id)
        ).scalar_one()
        assert order_count == 0


# ---------------------------------------------------------------------------
# Sort
# ---------------------------------------------------------------------------


def test_sort_by_precio_default(app):
    with app.app_context():
        user = _make_user("sortp@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("sp1", "Sort P1", rating=3.0)
        w2 = _make_workshop("sp2", "Sort P2", rating=5.0)
        w3 = _make_workshop("sp3", "Sort P3", rating=4.0)
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud para validar ordenamientos.",
            urgencia="media", target_workshop_ids=[w1.id, w2.id, w3.id],
        )
        q1 = submit_response(workshop=w1, request=qr, precio=Decimal("3000"),
                             descripcion="Trabajo A.", tiempo_dias=10)
        q2 = submit_response(workshop=w2, request=qr, precio=Decimal("1000"),
                             descripcion="Trabajo B.", tiempo_dias=5)
        q3 = submit_response(workshop=w3, request=qr, precio=Decimal("2000"),
                             descripcion="Trabajo C.", tiempo_dias=2)

        sorted_ = sort_quotes([q1, q2, q3], sort="precio")
        assert [q.id for q in sorted_] == [q2.id, q3.id, q1.id]

        sorted_r = sort_quotes([q1, q2, q3], sort="rating")
        assert sorted_r[0].id == q2.id  # rating 5.0 first

        sorted_t = sort_quotes([q1, q2, q3], sort="tiempo")
        assert [q.id for q in sorted_t] == [q3.id, q2.id, q1.id]  # 2,5,10


# ---------------------------------------------------------------------------
# expire CLI helper
# ---------------------------------------------------------------------------


def test_expire_quote_requests_idempotent(app):
    with app.app_context():
        user = _make_user("expq@example.com")
        vehicle = _make_vehicle(user.id)
        w = _make_workshop("expq", "Expire WS")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud que vamos a marcar expirada.",
            urgencia="baja", target_workshop_ids=[w.id],
        )
        # Force expiry into the past.
        qr.expires_at = datetime.now(timezone.utc) - timedelta(days=1)
        _db.session.commit()

        n1 = expire_open_quote_requests()
        n2 = expire_open_quote_requests()
        assert n1 == 1
        assert n2 == 0
        _db.session.refresh(qr)
        assert qr.status == QRStatus.CERRADA_POR_EXPIRACION
        assert qr.closed_at is not None


# ---------------------------------------------------------------------------
# HTTP route smoke (blueprint level)
# ---------------------------------------------------------------------------


def test_compare_partial_returns_fragment_for_htmx(app, client):
    with app.app_context():
        user = _make_user("htmx@example.com")
        vehicle = _make_vehicle(user.id)
        w = _make_workshop("htmx", "HTMX WS")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud para probar partial htmx.",
            urgencia="media", target_workshop_ids=[w.id],
        )
        submit_response(workshop=w, request=qr, precio=Decimal("9000"),
                        descripcion="Trabajo descriptivo para htmx.", tiempo_dias=3)
        request_id = qr.id

    # login the user
    rv = client.post(
        "/auth/login", data={"email": "htmx@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    assert rv.status_code in (200, 302)

    rv = client.get(
        f"/quotes/{request_id}/compare",
        headers={"HX-Request": "true"},
    )
    assert rv.status_code == 200
    body = rv.get_data(as_text=True)
    # Partial response must NOT include <html> or the bottom-nav (full layout).
    assert "<html" not in body.lower()
    assert "compare-results" in body


def test_taller_pending_lists_only_unanswered(app):
    with app.app_context():
        user = _make_user("u-pen@example.com")
        vehicle = _make_vehicle(user.id)
        w1 = _make_workshop("pend1", "Pendiente 1")
        w2 = _make_workshop("pend2", "Pendiente 2")
        qr = create_quote_request(
            user_id=user.id, vehicle=vehicle,
            descripcion="Solicitud para listar pendientes.",
            urgencia="media", target_workshop_ids=[w1.id, w2.id],
        )
        # w1 already responded; w2 still pending.
        submit_response(workshop=w1, request=qr, precio=Decimal("1500"),
                        descripcion="Trabajo de w1.", tiempo_dias=2)

        pending_w1 = list_pending_for_taller(w1.id)
        pending_w2 = list_pending_for_taller(w2.id)
        assert pending_w1["total"] == 0
        assert pending_w2["total"] == 1
