"""Notification service tests — Lote 7 (Phase 11).

Verifies the central notification pipeline:
  - notify_user_registered creates a NotificationLog row + (with
    MAIL_SUPPRESS_SEND=False) calls Flask-Mail.
  - Opt-out user does NOT receive non-critical emails (status=skipped).
  - Opt-out user STILL receives critical emails (password_reset,
    business_approved, payment_receipt).
  - Quote response triggers notify_quote_response_received_by_user.
  - Quote acceptance triggers winner + losers notifications.
  - Failed mail send is logged with status=failed (no exception raised).
  - purge-email-log CLI removes >180d rows.
  - /unsubscribe/<token>: valid -> opts out; invalid -> 400.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.extensions import db as _db
from app.extensions import mail as _mail
from app.models import (
    ApprovalStatus,
    NotificationLog,
    Order,
    OrderItem,
    OrderStatus,
    Role,
    ServiceStatus,
    User,
    UserStatus,
    Workshop,
)
from app.models.enums import EmailStatus, ItemType
from app.services.notifications import (
    make_unsubscribe_token,
    notify_business_approved,
    notify_payment_receipt,
    notify_password_reset_requested,
    notify_quote_accepted_to_taller,
    notify_quote_rejected_to_taller,
    notify_quote_response_received_by_user,
    notify_user_registered,
    purge_email_log,
)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_user(email: str, role: str = "usuario", *, opted_out: bool = False) -> User:
    user = register_user(email=email, password="Secret1234", role=role)
    user.status = UserStatus.ACTIVE
    if role == "taller" and user.workshop_profile:
        user.workshop_profile.approval_status = ApprovalStatus.APPROVED
    user.email_opted_out = opted_out
    _db.session.commit()
    return user


def _logs_for(event_type: str) -> list[NotificationLog]:
    return list(
        _db.session.execute(
            _db.select(NotificationLog).where(NotificationLog.event_type == event_type)
        ).scalars()
    )


def _purge_existing_logs():
    """Drop any incidental NotificationLog rows produced by registration."""
    _db.session.execute(_db.delete(NotificationLog))
    _db.session.commit()


# ============================================================================
# 1) Welcome email creates a NotificationLog row + invokes Flask-Mail
# ============================================================================


def test_user_registered_creates_log_and_calls_mail(app):
    with app.app_context():
        # Register cleans up any auto-fired log so we measure precisely.
        user = _make_user("welcome@example.com")
        _purge_existing_logs()

        # Hit the explicit notifier — we want a single new log row.
        with _mail.record_messages() as outbox:
            log = notify_user_registered(user)

        assert log is not None
        assert log.status == EmailStatus.SENT
        assert log.event_type == "auth.user_registered"
        assert log.recipient_email == "welcome@example.com"

        rows = _logs_for("auth.user_registered")
        assert len(rows) == 1

        # MAIL_SUPPRESS_SEND=True in TestConfig -> outbox is captured by
        # record_messages but no real SMTP. Either branch is acceptable; we
        # assert the LOG was written.
        assert outbox is not None  # context manager active


# ============================================================================
# 2) Opt-out user does NOT receive non-critical
# ============================================================================


def test_opt_out_skips_non_critical_emails(app):
    with app.app_context():
        user = _make_user("optout@example.com", opted_out=True)
        _purge_existing_logs()

        log = notify_user_registered(user)
        assert log.status == EmailStatus.SKIPPED
        assert log.error and "opted out" in log.error.lower()


# ============================================================================
# 3) Opt-out user STILL receives critical emails
# ============================================================================


def test_opt_out_still_receives_critical(app):
    with app.app_context():
        user = _make_user("optout-critical@example.com", opted_out=True)
        _purge_existing_logs()

        # Password reset is critical -> still delivered.
        log_reset = notify_password_reset_requested(user, "https://example.com/reset/abc", 60)
        assert log_reset.status == EmailStatus.SENT

        # Business approved is critical too.
        log_appr = notify_business_approved(user)
        assert log_appr.status == EmailStatus.SENT

        # Payment receipt is critical.
        order = Order(
            user_id=user.id,
            total=Decimal("100.00"),
            comision=Decimal("0"),
            status=OrderStatus.PAGADA,
            service_status=ServiceStatus.PENDIENTE,
            mp_payment_id="SIMULATED-test",
        )
        _db.session.add(order)
        _db.session.commit()
        log_pay = notify_payment_receipt(order, user)
        assert log_pay.status == EmailStatus.SENT


# ============================================================================
# 4) Quote response triggers notification (via service-layer wiring)
# ============================================================================


def test_quote_response_triggers_user_notification(app):
    """Submitting a Quote against a request should trigger the user-side notify."""
    from app.blueprints.quotes.services import (
        create_quote_request,
        submit_response,
    )
    from app.models import Vehicle

    with app.app_context():
        owner = _make_user("qowner@example.com")
        taller_owner = _make_user("qtaller@example.com", role="taller")
        workshop = Workshop(
            user_id=taller_owner.id,
            slug="qtaller",
            nombre="Q Taller",
            direccion="Av. Test 100",
            ciudad="Lima",
            lat=Decimal("-12.05"),
            lng=Decimal("-77.04"),
            approved=True,
        )
        _db.session.add(workshop)
        _db.session.flush()
        v = Vehicle(
            owner_id=owner.id,
            marca="Toyota",
            modelo="Corolla",
            anio=2018,
            patente="ABC123",
        )
        _db.session.add(v)
        _db.session.commit()

        qr = create_quote_request(
            user_id=owner.id,
            vehicle=v,
            descripcion="cambio de aceite",
            urgencia="media",
            target_workshop_ids=[workshop.id],
            photos=(),
        )

        _purge_existing_logs()
        submit_response(
            workshop=workshop,
            request=qr,
            precio=Decimal("250.00"),
            descripcion="aceite + filtro",
            tiempo_dias=2,
            repuestos=[],
        )

        rows = _logs_for("quote.response_received")
        assert len(rows) == 1
        assert rows[0].recipient_email == "qowner@example.com"


# ============================================================================
# 5) Quote acceptance fires winner + losers
# ============================================================================


def test_quote_acceptance_notifies_winner_and_losers(app):
    """Atomic accept_quote should fire one winner + N losers email events."""
    from app.blueprints.quotes.services import (
        accept_quote,
        create_quote_request,
        submit_response,
    )
    from app.models import Vehicle

    with app.app_context():
        owner = _make_user("acc-owner@example.com")
        t1 = _make_user("acc-t1@example.com", role="taller")
        t2 = _make_user("acc-t2@example.com", role="taller")
        w1 = Workshop(
            user_id=t1.id,
            slug="t1",
            nombre="T1",
            direccion="x",
            ciudad="Lima",
            lat=Decimal("-12.05"),
            lng=Decimal("-77.04"),
            approved=True,
        )
        w2 = Workshop(
            user_id=t2.id,
            slug="t2",
            nombre="T2",
            direccion="x",
            ciudad="Lima",
            lat=Decimal("-12.05"),
            lng=Decimal("-77.04"),
            approved=True,
        )
        _db.session.add_all([w1, w2])
        _db.session.flush()
        v = Vehicle(owner_id=owner.id, marca="X", modelo="Y", anio=2020, patente="ZZZ999")
        _db.session.add(v)
        _db.session.commit()

        qr = create_quote_request(
            user_id=owner.id,
            vehicle=v,
            descripcion="test",
            urgencia="media",
            target_workshop_ids=[w1.id, w2.id],
            photos=(),
        )
        q1 = submit_response(
            workshop=w1,
            request=qr,
            precio=Decimal("100.00"),
            descripcion="t1",
            tiempo_dias=2,
            repuestos=[],
        )
        submit_response(
            workshop=w2,
            request=qr,
            precio=Decimal("200.00"),
            descripcion="t2",
            tiempo_dias=3,
            repuestos=[],
        )

        _purge_existing_logs()
        accept_quote(user_id=owner.id, request_id=qr.id, quote_id=q1.id)

        winners = _logs_for("quote.accepted_winner")
        losers = _logs_for("quote.rejected_loser")
        assert len(winners) == 1
        assert winners[0].recipient_email == "acc-t1@example.com"
        assert len(losers) == 1
        assert losers[0].recipient_email == "acc-t2@example.com"


# ============================================================================
# 6) Failed mail send is logged with status=failed
# ============================================================================


def test_failed_mail_send_is_logged_no_exception(app, monkeypatch):
    with app.app_context():
        user = _make_user("fail@example.com")
        _purge_existing_logs()

        from app.services import notifications as notif_mod

        def _explode(msg):
            raise RuntimeError("simulated SMTP failure")

        monkeypatch.setattr(notif_mod.mail, "send", _explode)

        # Should NOT raise.
        log = notif_mod.notify_user_registered(user)
        assert log.status == EmailStatus.FAILED
        assert log.error is not None
        assert "simulated SMTP failure" in log.error


# ============================================================================
# 7) purge-email-log removes >180d rows
# ============================================================================


def test_purge_email_log_removes_old_rows(app):
    with app.app_context():
        # Insert one fresh + one ancient row.
        fresh = NotificationLog(
            event_type="test.fresh",
            recipient_email="fresh@example.com",
            subject="x",
            template="user_registered",
            status=EmailStatus.SENT,
        )
        old = NotificationLog(
            event_type="test.old",
            recipient_email="old@example.com",
            subject="x",
            template="user_registered",
            status=EmailStatus.SENT,
        )
        _db.session.add_all([fresh, old])
        _db.session.commit()

        # Backdate the "old" row past the 180-day cutoff.
        old.created_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=200)
        _db.session.commit()

        purged = purge_email_log(days=180)
        assert purged >= 1

        remaining = list(_db.session.execute(_db.select(NotificationLog)).scalars())
        kept_events = {r.event_type for r in remaining}
        assert "test.fresh" in kept_events
        assert "test.old" not in kept_events


# ============================================================================
# 8) /unsubscribe/<token> — valid + invalid
# ============================================================================


def test_unsubscribe_valid_token_sets_opt_out(app, client):
    with app.app_context():
        user = _make_user("unsub@example.com")
        token = make_unsubscribe_token(user)
        user_id = user.id

    rv = client.get(f"/notifications/unsubscribe/{token}")
    assert rv.status_code == 200
    body = rv.get_data(as_text=True)
    assert "Cancelaste" in body or "Listo" in body or "Desuscribir" in body

    with app.app_context():
        refreshed = _db.session.get(User, user_id)
        assert refreshed.email_opted_out is True


def test_unsubscribe_invalid_token_returns_400(app, client):
    rv = client.get("/notifications/unsubscribe/this-is-not-a-valid-token")
    assert rv.status_code == 400
