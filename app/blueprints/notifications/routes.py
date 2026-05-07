"""Notifications blueprint — unsubscribe route + helpers (Phase 11)."""
from __future__ import annotations

from flask import abort, render_template

from app.blueprints.notifications import bp
from app.extensions import db
from app.models import User
from app.services.notifications import read_unsubscribe_token
from app.utils.audit import audit


@bp.get("/unsubscribe/<token>")
def unsubscribe(token: str):
    """Single-click opt-out. itsdangerous-signed token bound to the user_id.

    Invalid / tampered token -> 400 (renders the same template with a flag).
    Valid token -> sets ``User.email_opted_out = True`` (idempotent) and
    confirms via ``unsubscribe_confirm.html``.
    """
    uid = read_unsubscribe_token(token)
    if uid is None:
        return render_template("notifications/unsubscribe_confirm.html", success=False, user=None), 400

    user = db.session.get(User, uid)
    if user is None:
        return render_template("notifications/unsubscribe_confirm.html", success=False, user=None), 400

    if not user.email_opted_out:
        user.email_opted_out = True
        db.session.commit()
        audit("notification.unsubscribed", target_id=user.id)
    return render_template("notifications/unsubscribe_confirm.html", success=True, user=user)
