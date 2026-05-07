"""Shared pytest fixtures for the GIULIANO PMV test suite.

Lote 9 expansion (Phase 15.1, 15.6):
  - ``factories`` — wires factory_boy factories to the active DB session.
  - ``auth`` — small login helper.
  - ``monkeypatch_nominatim`` — opt-in mock for Nominatim geocoding to avoid
    network in geo-related tests.
"""
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import pytest

# Ensure the project root is on sys.path when pytest is invoked from any cwd.
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Set test config BEFORE creating the app.
os.environ.setdefault("FLASK_CONFIG", "test")

from app import create_app  # noqa: E402
from app.extensions import db as _db  # noqa: E402


@pytest.fixture
def app():
    app = create_app("test")
    with app.app_context():
        _db.create_all()
        yield app
        _db.session.remove()
        _db.drop_all()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    return _db


# ---------------------------------------------------------------------------
# factory_boy plumbing — bind factories to the active session each test.
# ---------------------------------------------------------------------------


@pytest.fixture
def factories(app):
    """Return the factories module with its session pre-bound.

    Usage::

        def test_thing(factories):
            user = factories.UserFactory()
            assert user.id is not None
    """
    from tests import factories as _factories

    _factories.bind_session(_db.session)
    return _factories


# ---------------------------------------------------------------------------
# auth helper — tiny login wrapper.
# ---------------------------------------------------------------------------


@pytest.fixture
def auth(client):
    """Login helper. Usage::

        def test_thing(client, auth, factories):
            u = factories.UserFactory(email="bob@x.com")
            auth.login(u.email, "Secret1234")
    """
    class _Auth:
        def login(self, email: str, password: str = "Secret1234"):
            return client.post(
                "/auth/login",
                data={"email": email, "password": password},
                follow_redirects=False,
            )

        def logout(self):
            return client.post("/auth/logout", follow_redirects=False)

    return _Auth()


# ---------------------------------------------------------------------------
# Nominatim mock — opt-in via fixture, NOT autouse.
# ---------------------------------------------------------------------------


@pytest.fixture
def monkeypatch_nominatim(monkeypatch):
    """Replace ``geocode_address`` with a deterministic Lima-coords stub.

    Returns the stub so tests can assert it was called. Tests that need a
    custom return value can monkeypatch on top.
    """
    calls: list[str] = []

    def fake_geocode(address: str):
        calls.append(address)
        return (-12.0464, -77.0428)

    monkeypatch.setattr("app.utils.geo.geocode_address", fake_geocode)
    # Also patch the symbol where the workshops blueprint imports it.
    try:
        monkeypatch.setattr(
            "app.blueprints.workshops.services.geocode_address", fake_geocode
        )
    except (AttributeError, ImportError):
        pass

    return SimpleNamespace(calls=calls)
