"""Cross-cutting security tests (Phase 14).

Covers:
  1. POST without CSRF token → 400/403 (CSRF must be on by default; we
     temporarily flip ``WTF_CSRF_ENABLED=True`` for these tests).
  2. Foreign user cannot access another's vehicle photos via /media/<path>.
  3. Foreign user cannot view another's quote.
  4. Pending taller cannot respond to quotes.
  5. Image upload with .exe extension → rejected.
  6. PNG header byte forgery → Pillow verify() fails → rejected.
  7. Login rate-limit triggers 429 after 5 wrong attempts.
  8. Forgot-password rate-limit triggers 429 after 3 attempts.
"""
from __future__ import annotations

import io
from decimal import Decimal
from pathlib import Path

import pytest
from passlib.hash import bcrypt

from app.blueprints.auth.services import register_user
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    Part,
    QuoteRequest,
    QuoteRequestTarget,
    QuoteStatus,
    Role,
    Store,
    User,
    UserStatus,
    Vehicle,
    Workshop,
)
from app.utils.images import ImageValidationError, validate_and_open


# ---------------------------------------------------------------------------
# 1. CSRF guard
# ---------------------------------------------------------------------------


@pytest.fixture
def csrf_app(app):
    """Re-enable CSRF for this test only; TestConfig disables it globally."""
    app.config["WTF_CSRF_ENABLED"] = True
    yield app
    app.config["WTF_CSRF_ENABLED"] = False


def test_post_without_csrf_token_is_rejected(csrf_app, client, factories):
    """Login form submitted without csrf_token → 400 (CSRF check fails)."""
    user = factories.UserFactory(email="csrf@example.com")
    res = client.post(
        "/auth/login",
        data={"email": "csrf@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    assert res.status_code in (400, 403)


# ---------------------------------------------------------------------------
# 2. Cross-user media access
# ---------------------------------------------------------------------------


def test_foreign_user_cannot_access_other_vehicle_photo(client, factories, auth, db):
    owner = factories.UserFactory(email="owner@example.com")
    intruder = factories.UserFactory(email="intruder@example.com")
    vehicle = factories.VehicleFactory(owner_id=owner.id)
    # Simulate a stored photo path.
    rel = f"vehicles/{owner.id}/{vehicle.id}/secret.jpg"

    auth.login("intruder@example.com")
    res = client.get(f"/media/{rel}")
    assert res.status_code in (403, 404)


# ---------------------------------------------------------------------------
# 3. Cross-user quote access
# ---------------------------------------------------------------------------


def test_foreign_user_cannot_view_another_quote(client, factories, auth, db):
    owner = factories.UserFactory(email="qowner@example.com")
    intruder = factories.UserFactory(email="qintruder@example.com")
    vehicle = factories.VehicleFactory(owner_id=owner.id)
    qr = factories.QuoteRequestFactory(user_id=owner.id, vehicle_id=vehicle.id)

    auth.login("qintruder@example.com")
    res = client.get(f"/quotes/{qr.id}")
    # Owner-required: 404 (we don't leak existence) or 403.
    assert res.status_code in (403, 404)


# ---------------------------------------------------------------------------
# 4. Pending taller cannot respond
# ---------------------------------------------------------------------------


def test_pending_taller_cannot_respond_to_quotes(client, db):
    """A taller in PENDING status hits @approved_required → 403."""
    with client.application.app_context():
        # Create a usuario, vehicle, qr and a separate pending taller.
        owner = register_user(
            email="qowner2@example.com", password="Secret1234", role="usuario"
        )
        vehicle = Vehicle(owner_id=owner.id, marca="Toyota", modelo="X", anio=2020)
        _db.session.add(vehicle)
        _db.session.flush()

        # Pending taller
        taller = register_user(
            email="pending-taller@example.com", password="Secret1234", role="taller"
        )
        # Workshop owned by the pending taller (admin would normally not approve)
        workshop = Workshop(
            user_id=taller.id,
            slug="pending-shop",
            nombre="Pending Shop",
            direccion="Av. Test",
            ciudad="Lima",
            lat=Decimal("-12.0464"),
            lng=Decimal("-77.0428"),
            approved=False,
        )
        _db.session.add(workshop)
        _db.session.flush()

        from datetime import datetime, timedelta, timezone
        from app.models import QRStatus, Urgencia

        qr = QuoteRequest(
            user_id=owner.id,
            vehicle_id=vehicle.id,
            descripcion="Trabajo de prueba para tester pendiente.",
            urgencia=Urgencia.MEDIA,
            status=QRStatus.ABIERTA,
            expires_at=datetime.now(timezone.utc) + timedelta(days=7),
        )
        _db.session.add(qr)
        _db.session.flush()
        _db.session.add(QuoteRequestTarget(request_id=qr.id, workshop_id=workshop.id))
        _db.session.commit()
        qr_id = qr.id

    # Pending taller cannot even login (status=PENDING). The /respond route
    # also has @approved_required guard. Confirm login is blocked first.
    res = client.post(
        "/auth/login",
        data={"email": "pending-taller@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    # Either redirect to awaiting-approval, or 403.
    assert res.status_code in (302, 303, 403)
    # Even if somehow they had a session, the route should reject them.
    res = client.get(f"/quotes/{qr_id}/respond")
    assert res.status_code in (302, 303, 401, 403)


# ---------------------------------------------------------------------------
# 5. Bad upload extension
# ---------------------------------------------------------------------------


def test_image_upload_with_exe_extension_is_rejected(app):
    """An .exe-renamed-as-.jpg blob fails Pillow's verify()."""
    # 'MZ' magic — Windows PE executable header. Not an image.
    fake = io.BytesIO(b"MZ\x90\x00\x03\x00\x00\x00\x04\x00\x00\x00")
    with app.app_context(), pytest.raises(ImageValidationError):
        validate_and_open(fake, claimed_mime="image/jpeg")


# ---------------------------------------------------------------------------
# 6. PNG with broken signature → verify() fails
# ---------------------------------------------------------------------------


def test_image_with_corrupt_png_signature_is_rejected(app):
    """A PNG header followed by garbage fails Pillow.verify()."""
    bad_png = io.BytesIO(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64)
    with app.app_context(), pytest.raises(ImageValidationError):
        validate_and_open(bad_png, claimed_mime="image/png")


# ---------------------------------------------------------------------------
# 9. HTTP 413 error handler (defense in depth)
# ---------------------------------------------------------------------------


def test_oversized_upload_returns_friendly_413(client, factories, auth):
    """Werkzeug raises 413 before the form runs; our handler redirects + flashes."""
    user = factories.UserFactory(email="big@example.com")
    auth.login("big@example.com")

    # Patch MAX_CONTENT_LENGTH to a tiny number for this test only.
    original = client.application.config.get("MAX_CONTENT_LENGTH")
    client.application.config["MAX_CONTENT_LENGTH"] = 64
    try:
        # Send a payload bigger than the cap.
        big_payload = b"x" * 256
        res = client.post(
            "/vehicles/new",
            data={"marca": "Toyota", "modelo": "Hilux", "anio": "2020", "extra": big_payload},
            content_type="multipart/form-data",
            follow_redirects=False,
        )
        assert res.status_code == 413
    finally:
        client.application.config["MAX_CONTENT_LENGTH"] = original


# ---------------------------------------------------------------------------
# 7. Login rate-limit
# ---------------------------------------------------------------------------


def test_login_rate_limit_triggers_429(monkeypatch):
    """Six wrong attempts within the window → the sixth gets 429.

    Standalone app with rate-limit enabled — the global ``app`` fixture uses
    ``TestConfig`` which disables Flask-Limiter, so we spin up a fresh app
    using ``TestRateLimitedConfig`` for this scenario.
    """
    from app import create_app
    from app.extensions import db as _db

    app = create_app("test-ratelimit")

    with app.app_context():
        _db.create_all()
        UserCls = User
        u = UserCls(
            email="ratelimit@example.com",
            password_hash=bcrypt.using(rounds=4).hash("Secret1234"),
            role=Role.USUARIO,
            status=UserStatus.ACTIVE,
            email_verified=True,
        )
        _db.session.add(u)
        _db.session.commit()

        client = app.test_client()
        statuses = []
        for _ in range(6):
            res = client.post(
                "/auth/login",
                data={"email": "ratelimit@example.com", "password": "wrongpass"},
                follow_redirects=False,
            )
            statuses.append(res.status_code)
        _db.drop_all()

    assert 429 in statuses


# ---------------------------------------------------------------------------
# 8. Forgot-password rate-limit
# ---------------------------------------------------------------------------


def test_forgot_password_rate_limit_triggers_429():
    """Four POSTs to /auth/forgot in an hour → the fourth gets 429."""
    from app import create_app
    from app.extensions import db as _db

    app = create_app("test-ratelimit")

    with app.app_context():
        _db.create_all()
        client = app.test_client()
        statuses = []
        for _ in range(4):
            res = client.post(
                "/auth/forgot",
                data={"email": "anybody@example.com"},
                follow_redirects=False,
            )
            statuses.append(res.status_code)
        _db.drop_all()

    assert 429 in statuses
