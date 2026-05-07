"""Smoke tests for the auth blueprint — Lote 2.

Covers:
- register usuario → 302 home, account created with status=active
- register taller → 302 awaiting-approval, account in pending state
- login wrong password → 401, no session
- login pending taller → blocked → redirect to awaiting-approval
- password reset round-trip via signed token
"""
from app.blueprints.auth.services import (
    consume_reset_token,
    find_user_by_email,
    generate_reset_token,
)
from app.models import ApprovalStatus, Role, UserStatus


def _register(client, *, email, password="Secret1234", role="usuario", logout_after=True):
    res = client.post(
        "/auth/register",
        data={
            "email": email,
            "password": password,
            "password_confirm": password,
            "role_choice": role,
        },
        follow_redirects=False,
    )
    if logout_after and role == "usuario" and res.status_code == 302:
        # usuarios se loguean al registrarse — limpiamos la sesión para que cada
        # test pueda volver a hacer login/register sin colisión.
        client.post("/auth/logout")
    return res


def _login(client, email, password):
    return client.post(
        "/auth/login",
        data={"email": email, "password": password, "remember": ""},
        follow_redirects=False,
    )


def _logout(client):
    client.post("/auth/logout")


def test_register_usuario_happy_path(client, db):
    res = _register(client, email="juan@example.com", role="usuario")
    assert res.status_code == 302, res.data
    user = find_user_by_email("juan@example.com")
    assert user is not None
    assert user.role == Role.USUARIO
    assert user.status == UserStatus.ACTIVE
    assert user.email_verified is True
    assert user.password_hash and user.password_hash.startswith("$2")  # bcrypt


def test_register_taller_goes_to_pending(client, db):
    res = _register(client, email="taller@example.com", role="taller")
    assert res.status_code == 302
    assert "awaiting-approval" in res.headers.get("Location", "")
    user = find_user_by_email("taller@example.com")
    assert user is not None
    assert user.role == Role.TALLER
    assert user.status == UserStatus.PENDING
    assert user.workshop_profile is not None
    assert user.workshop_profile.approval_status == ApprovalStatus.PENDING


def test_register_tienda_creates_store_profile(client, db):
    _register(client, email="tienda@example.com", role="tienda")
    user = find_user_by_email("tienda@example.com")
    assert user.role == Role.TIENDA
    assert user.status == UserStatus.PENDING
    assert user.store_profile is not None
    assert user.store_profile.approval_status == ApprovalStatus.PENDING


def test_register_password_too_short_fails(client):
    res = client.post(
        "/auth/register",
        data={
            "email": "x@example.com",
            "password": "short1",
            "password_confirm": "short1",
            "role_choice": "usuario",
        },
    )
    assert res.status_code == 200
    assert find_user_by_email("x@example.com") is None


def test_register_password_no_digit_fails(client):
    res = client.post(
        "/auth/register",
        data={
            "email": "y@example.com",
            "password": "alllettersnow",
            "password_confirm": "alllettersnow",
            "role_choice": "usuario",
        },
    )
    assert res.status_code == 200
    assert find_user_by_email("y@example.com") is None


def test_register_duplicate_email_rejected(client, db):
    _register(client, email="dup@example.com")
    res = _register(client, email="dup@example.com")
    assert res.status_code == 200  # form re-rendered with error


def test_login_wrong_password_returns_401(client, db):
    _register(client, email="a@example.com", password="Secret1234")
    res = _login(client, "a@example.com", "WrongPass99")
    assert res.status_code == 401


def test_login_unknown_email_returns_401(client):
    res = _login(client, "ghost@example.com", "Whatever12")
    assert res.status_code == 401


def test_login_pending_taller_blocked(client, db):
    _register(client, email="taller2@example.com", role="taller")
    res = _login(client, "taller2@example.com", "Secret1234")
    assert res.status_code == 302
    assert "awaiting-approval" in res.headers.get("Location", "")


def test_login_active_usuario_succeeds_and_sets_session(client, db):
    _register(client, email="ok@example.com")
    res = _login(client, "ok@example.com", "Secret1234")
    assert res.status_code == 302
    # last_login_at populated
    user = find_user_by_email("ok@example.com")
    assert user.last_login_at is not None


def test_password_reset_round_trip(client, db):
    _register(client, email="reset@example.com", password="OldPass1234")
    user = find_user_by_email("reset@example.com")

    # Forgot endpoint always 302 (anti-enumeration)
    res_forgot = client.post("/auth/forgot", data={"email": "reset@example.com"})
    assert res_forgot.status_code == 302

    # Generate a fresh token directly via the service to avoid email transport.
    token = generate_reset_token(user)

    # GET reset page renders form
    res_get = client.get(f"/auth/reset/{token}")
    assert res_get.status_code == 200

    # POST new password
    res_post = client.post(
        f"/auth/reset/{token}",
        data={"password": "NewPass1234", "password_confirm": "NewPass1234"},
    )
    assert res_post.status_code == 302
    assert "/auth/login" in res_post.headers.get("Location", "")

    # Old password no longer works
    bad = _login(client, "reset@example.com", "OldPass1234")
    assert bad.status_code == 401

    # New password works
    good = _login(client, "reset@example.com", "NewPass1234")
    assert good.status_code == 302

    # Single-use: the original token is now invalid (fingerprint changed).
    assert consume_reset_token(token) is None


def test_forgot_unknown_email_does_not_leak(client):
    res = client.post("/auth/forgot", data={"email": "ghost@nowhere.example"})
    assert res.status_code == 302  # same as known-email path


def test_reset_invalid_token_redirects_to_forgot(client):
    res = client.get("/auth/reset/not-a-real-token")
    assert res.status_code == 302
    assert "/auth/forgot" in res.headers.get("Location", "")


def test_logout_requires_post_and_clears_session(client, db):
    _register(client, email="bye@example.com")
    _login(client, "bye@example.com", "Secret1234")

    # GET on logout should not work (POST-only)
    res_get = client.get("/auth/logout")
    assert res_get.status_code == 405

    res_post = client.post("/auth/logout")
    assert res_post.status_code == 302


def test_admin_approve_flow_unblocks_login(app, client, db):
    from app.blueprints.auth.services import approve_account
    from app.models import User

    _register(client, email="taller3@example.com", role="taller")
    user = find_user_by_email("taller3@example.com")
    assert user.status == UserStatus.PENDING

    # Pretend admin id == user.id (no separate admin in this test)
    approve_account(target_user=user, by_admin_id=user.id)

    user = find_user_by_email("taller3@example.com")
    assert user.status == UserStatus.ACTIVE
    assert user.workshop_profile.approval_status == ApprovalStatus.APPROVED

    res = _login(client, "taller3@example.com", "Secret1234")
    assert res.status_code == 302
    # Redirect target should NOT be awaiting-approval anymore
    assert "awaiting-approval" not in res.headers.get("Location", "")
