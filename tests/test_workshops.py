"""Workshops blueprint tests — search (bbox + haversine), profile gate, geocode cache."""
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.blueprints.workshops.services import search_workshops
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    GeocodeCache,
    Service,
    UserStatus,
    Workshop,
    WorkshopProfile,
)
from app.utils import geo as geo_utils


def _make_workshop(*, slug, nombre, lat, lng, ciudad="CABA", approved=True, rating=4.0, services=()):
    user = register_user(email=f"taller-{slug}@example.com", password="Secret1234", role="taller")
    user.status = UserStatus.ACTIVE
    profile = user.workshop_profile
    profile.approval_status = ApprovalStatus.APPROVED
    workshop = Workshop(
        user_id=user.id,
        slug=slug,
        nombre=nombre,
        direccion=f"Av. {nombre}",
        ciudad=ciudad,
        barrio="Palermo",
        lat=Decimal(str(lat)),
        lng=Decimal(str(lng)),
        rating_avg=Decimal(str(rating)),
        rating_count=10,
        approved=approved,
    )
    _db.session.add(workshop)
    _db.session.flush()

    if services:
        catalog = []
        for code in services:
            existing = _db.session.execute(_db.select(Service).where(Service.codigo == code)).scalar_one_or_none()
            if not existing:
                existing = Service(codigo=code, nombre=code.replace("-", " ").title())
                _db.session.add(existing)
                _db.session.flush()
            catalog.append(existing)
        workshop.services = catalog
    _db.session.commit()
    return workshop


# ---------- search ------------------------------------------------------- #


def test_search_returns_only_approved(app):
    with app.app_context():
        _make_workshop(slug="aprobado", nombre="Taller A", lat=-34.60, lng=-58.40, approved=True)
        _make_workshop(slug="pendiente", nombre="Taller B", lat=-34.61, lng=-58.41, approved=False)
        result = search_workshops(lat=-34.6, lng=-58.4, radius_km=5)
        slugs = [w.slug for (w, _) in result["entries"]]
        assert "aprobado" in slugs
        assert "pendiente" not in slugs


def test_search_haversine_filters_outside_radius(app):
    with app.app_context():
        _make_workshop(slug="cerca", nombre="Cerca", lat=-34.605, lng=-58.405)
        _make_workshop(slug="lejos", nombre="Lejos", lat=-35.6, lng=-59.5)
        result = search_workshops(lat=-34.6, lng=-58.4, radius_km=5)
        slugs = [w.slug for (w, _) in result["entries"]]
        assert "cerca" in slugs
        assert "lejos" not in slugs


def test_search_text_query_matches_name(app):
    with app.app_context():
        _make_workshop(slug="frenos", nombre="Frenos del Sur", lat=-34.60, lng=-58.40)
        _make_workshop(slug="otros", nombre="Mecánica General", lat=-34.61, lng=-58.41)
        result = search_workshops(query="frenos", lat=-34.6, lng=-58.4, radius_km=10)
        slugs = [w.slug for (w, _) in result["entries"]]
        assert slugs == ["frenos"]


def test_search_filter_by_service_code(app):
    with app.app_context():
        _make_workshop(slug="con-frenos", nombre="A", lat=-34.6, lng=-58.4, services=["frenos"])
        _make_workshop(slug="sin", nombre="B", lat=-34.61, lng=-58.41, services=["aceite"])
        result = search_workshops(lat=-34.6, lng=-58.4, radius_km=10, services=["frenos"])
        slugs = [w.slug for (w, _) in result["entries"]]
        assert slugs == ["con-frenos"]


def test_search_sort_by_rating(app):
    with app.app_context():
        _make_workshop(slug="lo", nombre="Low", lat=-34.6, lng=-58.4, rating=3.0)
        _make_workshop(slug="hi", nombre="Hi", lat=-34.61, lng=-58.41, rating=4.8)
        result = search_workshops(lat=-34.6, lng=-58.4, radius_km=10, sort="rating_desc")
        slugs = [w.slug for (w, _) in result["entries"]]
        assert slugs[0] == "hi"


def test_search_empty_result(app):
    with app.app_context():
        # No workshops exist
        result = search_workshops(lat=-34.6, lng=-58.4, radius_km=5)
        assert result["entries"] == []
        assert result["total"] == 0


# ---------- geocode cache ------------------------------------------------ #


def test_geocode_cache_hit_avoids_network(app, monkeypatch):
    with app.app_context():
        _db.session.add(
            GeocodeCache(
                query_hash=geo_utils._hash("Av. Corrientes 1234"),
                query_text="Av. Corrientes 1234",
                lat=Decimal("-34.6037"),
                lng=Decimal("-58.3816"),
                expires_at=datetime.now(timezone.utc) + timedelta(days=30),
            )
        )
        _db.session.commit()

        called = {"n": 0}

        def fake_request(*a, **kw):
            called["n"] += 1
            return [{"lat": "0", "lon": "0"}]

        monkeypatch.setattr(geo_utils, "_request_nominatim", fake_request)
        coords = geo_utils.geocode_address("Av. Corrientes 1234")
        assert coords == (-34.6037, -58.3816)
        assert called["n"] == 0  # network was NOT called.


def test_geocode_caches_after_lookup(app, monkeypatch):
    with app.app_context():
        monkeypatch.setattr(
            geo_utils,
            "_request_nominatim",
            lambda *a, **kw: [{"lat": "-34.5", "lon": "-58.5"}],
        )
        coords = geo_utils.geocode_address("Calle Falsa 123")
        assert coords == (-34.5, -58.5)
        cached = _db.session.execute(_db.select(GeocodeCache)).scalars().all()
        assert len(cached) == 1


# ---------- routes / permissions ----------------------------------------- #


def test_anonymous_can_view_search(client, db):
    res = client.get("/workshops")
    assert res.status_code == 200


def test_anonymous_can_view_workshop_detail_if_approved(client, db, app):
    with app.app_context():
        _make_workshop(slug="visible", nombre="Visible", lat=-34.6, lng=-58.4, approved=True)
    res = client.get("/workshops/visible")
    assert res.status_code == 200


def test_workshop_detail_404_when_pending(client, db, app):
    with app.app_context():
        _make_workshop(slug="hidden", nombre="Hidden", lat=-34.6, lng=-58.4, approved=False)
    res = client.get("/workshops/hidden")
    assert res.status_code == 404


def test_pending_taller_blocked_from_profile_edit(client, db, app):
    """A taller-user with profile.approval_status=pending is bounced to /auth/awaiting-approval."""
    user = register_user(email="pending@example.com", password="Secret1234", role="taller")
    # Force-activate the user account so login passes; profile stays pending.
    user.status = UserStatus.ACTIVE
    _db.session.commit()
    client.post("/auth/login", data={"email": user.email, "password": "Secret1234"})

    res = client.get("/workshops/me/edit", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/awaiting-approval" in res.headers["Location"]


def test_approved_taller_can_view_dashboard(client, db, app):
    user = register_user(email="approved@example.com", password="Secret1234", role="taller")
    user.status = UserStatus.ACTIVE
    user.workshop_profile.approval_status = ApprovalStatus.APPROVED
    _db.session.commit()
    client.post("/auth/login", data={"email": user.email, "password": "Secret1234"})

    res = client.get("/workshops/me")
    assert res.status_code == 200


def test_usuario_cannot_open_taller_dashboard(client, db, app):
    user = register_user(email="user@example.com", password="Secret1234", role="usuario")
    client.post("/auth/login", data={"email": user.email, "password": "Secret1234"})
    res = client.get("/workshops/me", follow_redirects=False)
    assert res.status_code == 403
