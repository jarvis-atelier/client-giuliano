"""Smoke tests for the dev workflow (Phase 15.5).

Bare-minimum sanity checks that the app boots, healthz responds, the auth
forms render, and the comparison route works against minimal seed data.
These run in a few hundred ms and catch import / wiring regressions
immediately. Intended to be `pytest -k smoke` in pre-push.
"""
from __future__ import annotations

from decimal import Decimal


def test_app_boots(app):
    """The app context exists and config is loaded as TestConfig."""
    assert app is not None
    assert app.config["TESTING"] is True


def test_healthz_returns_200(client):
    res = client.get("/healthz")
    assert res.status_code == 200
    assert res.get_json() == {"status": "ok"}


def test_login_form_renders(client):
    res = client.get("/auth/login")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore").lower()
    assert "email" in body and ("password" in body or "contraseña" in body)


def test_register_form_renders(client):
    res = client.get("/auth/register")
    assert res.status_code == 200
    body = res.data.decode("utf-8", errors="ignore").lower()
    assert "email" in body
    # role selectors must be present
    assert "usuario" in body or "taller" in body


def test_landing_renders(client):
    res = client.get("/")
    assert res.status_code == 200


def test_compare_route_with_seed(client, factories, auth, db):
    """End-to-end mini-flow: usuario + vehicle + QR + 1 quote → compare loads."""
    user = factories.UserFactory(email="smoker@example.com")
    vehicle = factories.VehicleFactory(owner_id=user.id)
    workshop = factories.WorkshopFactory()
    qr = factories.QuoteRequestFactory(user_id=user.id, vehicle_id=vehicle.id)
    factories.QuoteFactory(
        request_id=qr.id, workshop_id=workshop.id, precio_estimado=Decimal("1500.00")
    )

    auth.login("smoker@example.com")
    res = client.get(f"/quotes/{qr.id}/compare")
    assert res.status_code == 200
