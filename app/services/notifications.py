"""Central notification service for Lote 7 (Phase 11).

Implements the 13 transactional events from the PMV spec as ``notify_*``
functions. All of them route through :func:`send_email`, which:

  1. Resolves the recipient ``User`` (if any) and honors ``email_opted_out``
     for NON-CRITICAL events.
  2. Renders the matching HTML + plain-text Jinja templates under
     ``templates/emails/<event>.{html,txt}``.
  3. Sends via Flask-Mail. ``MAIL_SUPPRESS_SEND=True`` (TestConfig) makes
     this a no-op while still recording the ``NotificationLog`` row.
  4. Persists a ``NotificationLog`` row capturing event_type, recipient,
     subject, template, status, and any error.

Failures NEVER bubble up — a SMTP / template error is caught, logged, and
the request flow continues. Critical events bypass opt-out (password reset,
business approval/rejection, payment receipt).

Sync send is acceptable for the PMV. Documented async path: wrap
``mail.send(msg)`` in a future ``rq.Queue.enqueue(...)`` call when we
need >100 emails/min — out of scope for this lote.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from flask import current_app, render_template, url_for
from flask_mail import Message
from itsdangerous import BadSignature, SignatureExpired, URLSafeSerializer

from app.extensions import db, mail
from app.models import NotificationLog, User
from app.models.enums import EmailStatus
from app.utils.audit import audit


# ---------------------------------------------------------------------------
# Event metadata
# ---------------------------------------------------------------------------

# Critical events bypass the per-user opt-out flag. They cover legal /
# transactional necessities: account security, business approval lifecycle,
# and payment receipt.
CRITICAL_EVENTS: frozenset[str] = frozenset(
    {
        "auth.password_reset_request",
        "auth.business_approved",
        "auth.business_rejected",
        "checkout.payment_receipt",
    }
)

UNSUBSCRIBE_SALT = "notifications.unsubscribe"


# ---------------------------------------------------------------------------
# Token helpers (unsubscribe — non-expiring, single-purpose)
# ---------------------------------------------------------------------------


def _serializer() -> URLSafeSerializer:
    return URLSafeSerializer(current_app.config["SECRET_KEY"], salt=UNSUBSCRIBE_SALT)


def make_unsubscribe_token(user: User) -> str:
    return _serializer().dumps({"uid": int(user.id)})


def read_unsubscribe_token(token: str) -> Optional[int]:
    try:
        payload = _serializer().loads(token)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(payload, dict):
        return None
    uid = payload.get("uid")
    return int(uid) if isinstance(uid, int) else None


def _unsubscribe_url(user: User) -> Optional[str]:
    """Build a per-user unsubscribe URL when the request context allows it.

    Returns ``None`` outside of a request context (e.g., CLI batch runs)
    so templates can fall back to omitting the footer link.
    """
    try:
        token = make_unsubscribe_token(user)
        return url_for("notifications.unsubscribe", token=token, _external=True)
    except Exception:  # pragma: no cover — defensive (no request ctx)
        return None


# ---------------------------------------------------------------------------
# Template rendering helpers
# ---------------------------------------------------------------------------


def _render_pair(template: str, ctx: dict[str, Any]) -> tuple[str, str]:
    """Render the matching ``.html`` + ``.txt`` pair for a notification.

    The HTML template extends ``emails/_layout.html`` (AUTOBIT-styled).
    The plain text template is sent verbatim. If the HTML template is
    missing we degrade to text-only.
    """
    text = render_template(f"emails/{template}.txt", **ctx)
    try:
        html = render_template(f"emails/{template}.html", **ctx)
    except Exception:  # template missing -> text-only is fine
        html = None
    return text, html


# ---------------------------------------------------------------------------
# Core sender
# ---------------------------------------------------------------------------


def send_email(
    *,
    to: str,
    subject: str,
    template: str,
    context: Optional[dict[str, Any]] = None,
    event_type: str,
    recipient_user: Optional[User] = None,
) -> NotificationLog:
    """Render + send + log a transactional email.

    Args:
        to: Recipient email address.
        subject: Email subject (es-PE).
        template: Template stem (looked up as ``emails/<stem>.html`` and
            ``emails/<stem>.txt``).
        context: Jinja2 render context. Augmented automatically with
            brand globals + opt-out URL.
        event_type: Stable string identifier (e.g. ``quote.response``).
        recipient_user: Optional ``User`` row. When provided, ``email_opted_out``
            is honored for non-critical events.

    Returns:
        The persisted ``NotificationLog`` row (status SENT / FAILED / SKIPPED).
        Errors during send are caught — the function never raises.
    """
    ctx = dict(context or {})
    ctx.setdefault("BRAND_NAME", "AutoBit")
    ctx.setdefault("BRAND_RED", "#8E1F2A")
    ctx.setdefault("CURRENCY_SYMBOL", current_app.config.get("CURRENCY_SYMBOL", "S/"))
    ctx.setdefault("PHONE_CC", current_app.config.get("PHONE_CC", "+51"))
    ctx.setdefault("event_type", event_type)
    ctx.setdefault("subject", subject)

    is_critical = event_type in CRITICAL_EVENTS

    # Opt-out short-circuit for non-critical events.
    if recipient_user is not None and recipient_user.email_opted_out and not is_critical:
        log = NotificationLog(
            event_type=event_type,
            recipient_email=to,
            subject=subject,
            template=template,
            status=EmailStatus.SKIPPED,
            error="recipient opted out",
        )
        db.session.add(log)
        try:
            db.session.commit()
        except Exception:  # pragma: no cover
            db.session.rollback()
        audit("notification.skipped", target_id=getattr(recipient_user, "id", None), notif_event=event_type)
        return log

    # Augment ctx with unsubscribe url for non-critical mails when we can.
    if recipient_user is not None and not is_critical:
        ctx.setdefault("unsubscribe_url", _unsubscribe_url(recipient_user))
    else:
        ctx.setdefault("unsubscribe_url", None)

    # Render templates. If rendering fails altogether we can't send — log + return.
    try:
        body_text, body_html = _render_pair(template, ctx)
    except Exception as e:  # pragma: no cover — template authoring bug
        current_app.logger.exception("notification render failed for %s", template)
        log = NotificationLog(
            event_type=event_type,
            recipient_email=to,
            subject=subject,
            template=template,
            status=EmailStatus.FAILED,
            error=f"render error: {e}"[:500],
        )
        db.session.add(log)
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
        return log

    msg = Message(
        subject=subject,
        recipients=[to],
        body=body_text,
        html=body_html,
    )

    log_status = EmailStatus.SENT
    err: Optional[str] = None
    try:
        mail.send(msg)
    except Exception as e:  # broad: SMTP failure, DNS, rendering
        log_status = EmailStatus.FAILED
        err = str(e)[:500]
        current_app.logger.warning(
            "email send failed (event=%s, to=%s): %s", event_type, to, err
        )

    log = NotificationLog(
        event_type=event_type,
        recipient_email=to,
        subject=subject,
        template=template,
        status=log_status,
        error=err,
    )
    db.session.add(log)
    try:
        db.session.commit()
    except Exception:  # pragma: no cover
        db.session.rollback()

    audit(
        "notification.sent" if log_status == EmailStatus.SENT else "notification.failed",
        target_id=getattr(recipient_user, "id", None),
        notif_event=event_type,
        recipient=to,
    )
    return log


# ---------------------------------------------------------------------------
# 13 transactional events
# ---------------------------------------------------------------------------


def notify_user_registered(user: User) -> NotificationLog:
    """1. Welcome email when an end-user (rol=usuario) self-registers."""
    return send_email(
        to=user.email,
        subject="Bienvenido a AutoBit",
        template="user_registered",
        context={"user": user},
        event_type="auth.user_registered",
        recipient_user=user,
    )


def notify_business_pending_review(user: User) -> NotificationLog:
    """2. Taller / tienda submitted: their account is pending admin review."""
    return send_email(
        to=user.email,
        subject="Tu cuenta de negocio está en revisión — AutoBit",
        template="business_pending_review",
        context={"user": user},
        event_type="auth.business_pending",
        recipient_user=user,
    )


def notify_business_approved(user: User) -> NotificationLog:
    """3. Admin approved a taller / tienda — they can now operate (CRITICAL)."""
    return send_email(
        to=user.email,
        subject="Tu cuenta fue aprobada — AutoBit",
        template="business_approved",
        context={"user": user},
        event_type="auth.business_approved",
        recipient_user=user,
    )


def notify_business_rejected(user: User, reason: str) -> NotificationLog:
    """4. Admin rejected a taller / tienda with a motivo (CRITICAL)."""
    return send_email(
        to=user.email,
        subject="Tu cuenta fue rechazada — AutoBit",
        template="business_rejected",
        context={"user": user, "reason": reason},
        event_type="auth.business_rejected",
        recipient_user=user,
    )


def notify_password_reset_requested(user: User, reset_url: str, ttl_minutes: int = 60) -> NotificationLog:
    """5. Password reset link requested (CRITICAL)."""
    return send_email(
        to=user.email,
        subject="Recuperá tu contraseña — AutoBit",
        template="reset_password",
        context={"user": user, "reset_url": reset_url, "ttl_minutes": ttl_minutes},
        event_type="auth.password_reset_request",
        recipient_user=user,
    )


def notify_quote_request_received_by_taller(quote_request, taller_user: User) -> NotificationLog:
    """6. New quote request landed in a taller's queue."""
    return send_email(
        to=taller_user.email,
        subject="Nueva solicitud de cotización — AutoBit",
        template="quote_received",
        context={"user": taller_user, "qr": quote_request},
        event_type="quote.request_received",
        recipient_user=taller_user,
    )


def notify_quote_response_received_by_user(quote, owner_user: User) -> NotificationLog:
    """7. A taller responded — owner gets notified."""
    return send_email(
        to=owner_user.email,
        subject="Tenés una respuesta a tu cotización — AutoBit",
        template="quote_response",
        context={"user": owner_user, "quote": quote},
        event_type="quote.response_received",
        recipient_user=owner_user,
    )


def notify_quote_accepted_to_taller(quote, taller_user: User) -> NotificationLog:
    """8. Owner accepted this taller's quote — congrats!"""
    return send_email(
        to=taller_user.email,
        subject="¡Te aceptaron una cotización! — AutoBit",
        template="quote_accepted",
        context={"user": taller_user, "quote": quote},
        event_type="quote.accepted_winner",
        recipient_user=taller_user,
    )


def notify_quote_rejected_to_taller(quote, taller_user: User) -> NotificationLog:
    """9. Owner picked another taller — polite rejection note."""
    return send_email(
        to=taller_user.email,
        subject="No fuiste seleccionado esta vez — AutoBit",
        template="quote_rejected",
        context={"user": taller_user, "quote": quote},
        event_type="quote.rejected_loser",
        recipient_user=taller_user,
    )


def notify_quote_expired_to_user(quote_request, owner_user: User) -> NotificationLog:
    """10. Owner's quote request expired without selection."""
    return send_email(
        to=owner_user.email,
        subject="Tu solicitud de cotización expiró — AutoBit",
        template="quote_expired",
        context={"user": owner_user, "qr": quote_request},
        event_type="quote.expired",
        recipient_user=owner_user,
    )


def notify_quote_cancelled_to_taller(quote_request, taller_user: User) -> NotificationLog:
    """11. Owner cancelled the request before any quote was accepted."""
    return send_email(
        to=taller_user.email,
        subject="El cliente canceló su solicitud — AutoBit",
        template="quote_cancelled",
        context={"user": taller_user, "qr": quote_request},
        event_type="quote.cancelled",
        recipient_user=taller_user,
    )


def notify_payment_receipt(order, user: User) -> NotificationLog:
    """11. Payment confirmation receipt (CRITICAL)."""
    return send_email(
        to=user.email,
        subject=f"Comprobante de pago #{order.id} — AutoBit",
        template="payment_receipt",
        context={"user": user, "order": order},
        event_type="checkout.payment_receipt",
        recipient_user=user,
    )


def notify_job_status_changed(order, from_status, to_status, actor_user: Optional[User]) -> NotificationLog:
    """12. Service-job state transition — owner gets a status update."""
    owner = order.user if hasattr(order, "user") and order.user else db.session.get(User, order.user_id)
    return send_email(
        to=owner.email,
        subject=f"Estado de tu servicio #{order.id} — {_status_label(to_status)}",
        template="job_status_update",
        context={
            "user": owner,
            "order": order,
            "from_status": _status_label(from_status),
            "to_status": _status_label(to_status),
            "actor": actor_user,
        },
        event_type="job.status_changed",
        recipient_user=owner,
    )


def notify_job_finalized_review_request(order, user: User) -> NotificationLog:
    """13. Service is done — invite the user to leave a review."""
    return send_email(
        to=user.email,
        subject=f"¿Cómo te fue con tu servicio #{order.id}? — AutoBit",
        template="job_finalized_review_request",
        context={"user": user, "order": order},
        event_type="job.review_request",
        recipient_user=user,
    )


# ---------------------------------------------------------------------------
# Local helpers
# ---------------------------------------------------------------------------


def _status_label(status) -> str:
    """Map a ServiceStatus enum value to a human es-PE label."""
    raw = getattr(status, "value", status)
    return {
        "pendiente": "Pendiente",
        "en_proceso": "En proceso",
        "finalizado": "Finalizado",
    }.get(str(raw), str(raw))


# ---------------------------------------------------------------------------
# CLI: purge old NotificationLog rows
# ---------------------------------------------------------------------------


def purge_email_log(days: int = 180) -> int:
    """Delete NotificationLog rows older than ``days``. Idempotent.

    Returns the row count purged.
    """
    cutoff = datetime.now(timezone.utc).timestamp() - days * 86400
    rows = list(
        db.session.execute(
            db.select(NotificationLog).where(
                NotificationLog.created_at != None  # noqa: E711
            )
        ).scalars()
    )
    purged = 0
    for r in rows:
        ts = r.created_at
        if ts is None:
            continue
        # SQLite DateTime returns naive UTC; treat naive as UTC.
        ts_naive = ts.replace(tzinfo=None) if ts.tzinfo else ts
        epoch = datetime(1970, 1, 1)
        if (ts_naive - epoch).total_seconds() < cutoff:
            db.session.delete(r)
            purged += 1
    if purged:
        db.session.commit()
    return purged
