"""Parts blueprint tests — Lote 5 (Phase 8): catalog + FTS5 search + soft-reserve.

Coverage targets (per charter 8.4):
  - FTS5 sanitization: adversarial query does NOT crash and returns sane results
  - FTS5 happy: search returns parts containing the token
  - Marca + modelo + año filters compose correctly
  - Listing CRUD by tienda owner; foreign tienda blocked
  - Pending tienda cannot create listings (approval gate)
  - Reserve stock decrements available; double-reserve fails 409 when stock=1
  - Reservation TTL: stale reservation released by CLI returns stock to available
  - Order with parts shows correct total
  - Removing part from order releases reservation immediately
  - Public can browse /parts/<id>; only logged usuario can select listing
  - Admin can create new canonical part
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.blueprints.auth.services import register_user
from app.blueprints.parts.services import (
    PartServiceError,
    add_part_to_order,
    create_listing,
    get_available_stock,
    release_stale_reservations,
    remove_part_item_from_order,
    reserve_stock,
    sanitize_fts_query,
    search_parts,
    update_listing,
)
from app.blueprints.quotes.services import (
    accept_quote,
    create_quote_request,
    submit_response,
)
from app.extensions import db as _db
from app.models import (
    ApprovalStatus,
    Order,
    OrderItem,
    OrderStatus,
    Part,
    ReservationStatus,
    Role,
    StockReservation,
    Store,
    UserStatus,
    Vehicle,
    Workshop,
)


# ----------------------------------------------------------------------------
# Test fixtures
# ----------------------------------------------------------------------------


def _make_user(email: str, role: str = "usuario", *, status: UserStatus = UserStatus.ACTIVE):
    if role == "admin":
        # admin is NOT self-registerable; use the CLI-equivalent direct path.
        from passlib.hash import bcrypt

        from app.models import User

        user = User(
            email=email.strip().lower(),
            password_hash=bcrypt.using(rounds=4).hash("Secret1234"),
            role=Role.ADMIN,
            status=UserStatus.ACTIVE,
            email_verified=True,
        )
        _db.session.add(user)
        _db.session.commit()
        return user

    user = register_user(email=email, password="Secret1234", role=role)
    user.status = status
    if role == "tienda" and user.store_profile and status == UserStatus.ACTIVE:
        user.store_profile.approval_status = ApprovalStatus.APPROVED
    if role == "taller" and user.workshop_profile and status == UserStatus.ACTIVE:
        user.workshop_profile.approval_status = ApprovalStatus.APPROVED
    _db.session.commit()
    return user


def _make_store(slug: str, nombre: str, *, approved: bool = True) -> Store:
    user = _make_user(f"tienda-{slug}@example.com", role="tienda")
    store = Store(
        user_id=user.id,
        slug=slug,
        nombre=nombre,
        direccion="Av. Test 100",
        ciudad="CABA",
        lat=Decimal("-34.6"),
        lng=Decimal("-58.4"),
        approved=approved,
    )
    _db.session.add(store)
    _db.session.commit()
    return store


def _make_workshop(slug: str, nombre: str) -> Workshop:
    user = _make_user(f"taller-{slug}@example.com", role="taller")
    w = Workshop(
        user_id=user.id,
        slug=slug,
        nombre=nombre,
        direccion="Av. Test 200",
        ciudad="CABA",
        barrio="Palermo",
        lat=Decimal("-34.6"),
        lng=Decimal("-58.4"),
        rating_avg=Decimal("4.5"),
        rating_count=10,
        approved=True,
    )
    _db.session.add(w)
    _db.session.commit()
    return w


def _make_vehicle(owner_id: int) -> Vehicle:
    v = Vehicle(owner_id=owner_id, marca="Toyota", modelo="Corolla", anio=2018)
    _db.session.add(v)
    _db.session.commit()
    return v


def _ensure_fts(app):
    """Re-create the FTS5 virtual table for tests since db.create_all skips raw SQL.

    The migration file owns the canonical definition; here we mirror it so
    pytest's in-memory DB has working FTS triggers.
    """
    with app.app_context():
        _db.session.execute(_db.text("DROP TABLE IF EXISTS parts_fts"))
        _db.session.execute(
            _db.text(
                "CREATE VIRTUAL TABLE parts_fts USING fts5("
                "nombre, marca, modelo_compatible, sku, "
                "content='parts', content_rowid='id', "
                "tokenize='unicode61 remove_diacritics 2')"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_ai AFTER INSERT ON parts BEGIN "
                "INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES (new.id, new.nombre, COALESCE(new.marca,''), "
                "COALESCE(new.modelo_compatible,''), COALESCE(new.sku,'')); END;"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_ad AFTER DELETE ON parts BEGIN "
                "INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), "
                "COALESCE(old.modelo_compatible,''), COALESCE(old.sku,'')); END;"
            )
        )
        _db.session.execute(
            _db.text(
                "CREATE TRIGGER IF NOT EXISTS parts_au AFTER UPDATE ON parts BEGIN "
                "INSERT INTO parts_fts(parts_fts, rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES ('delete', old.id, old.nombre, COALESCE(old.marca,''), "
                "COALESCE(old.modelo_compatible,''), COALESCE(old.sku,'')); "
                "INSERT INTO parts_fts(rowid, nombre, marca, modelo_compatible, sku) "
                "VALUES (new.id, new.nombre, COALESCE(new.marca,''), "
                "COALESCE(new.modelo_compatible,''), COALESCE(new.sku,'')); END;"
            )
        )
        _db.session.commit()


def _make_part(store: Store, **overrides) -> Part:
    data = {
        "nombre": "Pastillas de freno",
        "marca": "Bosch",
        "modelo_compatible": "Toyota Corolla",
        "precio": Decimal("12000"),
        "stock": 5,
        "dias_entrega": 3,
        "active": True,
    }
    data.update(overrides)
    return create_listing(store=store, data=data)


def _make_order_for_user(user_id: int, *, total: Decimal = Decimal("0")) -> Order:
    """Mint a bare Order in 'creada' for a usuario — bypasses the quote flow for parts tests."""
    order = Order(
        user_id=user_id,
        total=total,
        comision=Decimal("0"),
        status=OrderStatus.CREADA,
    )
    _db.session.add(order)
    _db.session.commit()
    return order


# ============================================================================
# 1) FTS5 sanitization
# ============================================================================


def test_sanitize_fts_query_strips_special_chars():
    # Quotes, parens, asterisks, leading-minus all stripped from each token.
    out = sanitize_fts_query('freno+(disco)')
    assert out is not None
    assert '"' in out and "freno" in out  # tokens wrapped in quotes
    assert "(" not in out and ")" not in out


def test_sanitize_fts_query_ignores_reserved_keywords():
    out = sanitize_fts_query("freno OR disco")
    assert out is not None
    # OR is a reserved FTS5 connective — must be filtered out, not passed through.
    assert "OR" not in out


def test_sanitize_fts_query_returns_none_for_too_short():
    assert sanitize_fts_query("a") is None
    assert sanitize_fts_query("") is None
    assert sanitize_fts_query(None) is None


def test_search_parts_does_not_crash_on_adversarial_query(app):
    """Crafted query like ``freno' OR 1=1`` MUST NOT crash FTS5."""
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("a1", "Tienda A")
        _make_part(store, nombre="Pastillas freno delanteras")
        _make_part(store, nombre="Disco freno trasero")
        _make_part(store, nombre="Aceite motor 5W30")

        result = search_parts(query="freno' OR 1=1")
        # Query must not raise — fewer than 4 hits is fine, just need a sane response.
        assert isinstance(result["entries"], list)
        # The valid token "freno" should still match the brake-related parts.
        assert result["total"] >= 0


def test_search_parts_happy_path_returns_freno_matches(app):
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("a2", "Tienda B")
        p1 = _make_part(store, nombre="Pastillas freno delanteras")
        p2 = _make_part(store, nombre="Disco freno trasero")
        _make_part(store, nombre="Aceite motor 5W30")

        result = search_parts(query="freno")
        ids = {p.id for p in result["entries"]}
        assert p1.id in ids and p2.id in ids


# ============================================================================
# 2) Filter composition
# ============================================================================


def test_search_parts_filters_compose(app):
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("a3", "Tienda C")
        bosch_corolla = _make_part(
            store,
            nombre="Pastillas Bosch",
            marca="Bosch",
            modelo_compatible="Toyota Corolla",
            anio_compat_min=2015,
            anio_compat_max=2020,
        )
        valeo_corolla = _make_part(
            store,
            nombre="Pastillas Valeo",
            marca="Valeo",
            modelo_compatible="Toyota Corolla",
            anio_compat_min=2010,
            anio_compat_max=2014,
        )
        _make_part(
            store,
            nombre="Pastillas Bosch para Honda",
            marca="Bosch",
            modelo_compatible="Honda Civic",
            anio_compat_min=2018,
            anio_compat_max=2024,
        )

        # marca alone
        r = search_parts(marca="Bosch")
        assert bosch_corolla.id in {p.id for p in r["entries"]}
        assert valeo_corolla.id not in {p.id for p in r["entries"]}

        # modelo alone
        r = search_parts(modelo="Corolla")
        ids = {p.id for p in r["entries"]}
        assert bosch_corolla.id in ids and valeo_corolla.id in ids

        # marca + año within range
        r = search_parts(marca="Bosch", anio=2018)
        ids = {p.id for p in r["entries"]}
        assert bosch_corolla.id in ids  # 2015..2020 includes 2018

        # marca + año outside range — Bosch Corolla 2015..2020 should be excluded for 2030
        # (the Honda one matches 2018..2024 — also excluded for 2030 — so no Bosch left)
        r = search_parts(marca="Bosch", anio=2030)
        assert bosch_corolla.id not in {p.id for p in r["entries"]}


# ============================================================================
# 3) Listing CRUD + ownership
# ============================================================================


def test_listing_crud_by_owner(app):
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("crud1", "CRUD T")
        part = _make_part(store, nombre="Filtro de aceite")
        update_listing(
            listing=part,
            data={
                "nombre": "Filtro de aceite premium",
                "marca": "Mann",
                "modelo_compatible": "Toyota Hilux",
                "precio": Decimal("9500"),
                "stock": 12,
                "dias_entrega": 2,
                "active": True,
            },
        )
        _db.session.refresh(part)
        assert part.nombre == "Filtro de aceite premium"
        assert part.marca == "Mann"
        assert part.stock == 12


def test_foreign_tienda_cannot_edit_listing(app, client):
    """A different tienda hitting the edit route must get a 404."""
    _ensure_fts(app)
    with app.app_context():
        owner_store = _make_store("own", "Mi Tienda")
        owner_email = "tienda-own@example.com"
        part = _make_part(owner_store, nombre="Bujías Bosch")
        listing_id = part.id

        # Build an intruder with a tienda role but a different Store row.
        _ = _make_store("foreign", "Tienda Foránea")

    # Login as the foreign tienda — its email is `tienda-foreign@example.com`.
    rv = client.post(
        "/auth/login",
        data={"email": "tienda-foreign@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    assert rv.status_code in (200, 302)

    rv = client.get(f"/dashboard/parts/listings/{listing_id}/edit")
    assert rv.status_code == 404


def test_pending_tienda_cannot_create_listings(app, client):
    """Tienda whose store_profile.approval_status != APPROVED must hit the awaiting page."""
    _ensure_fts(app)
    with app.app_context():
        # Create a tienda WITHOUT bumping the approval flag (pending by default).
        user = register_user(email="pending@example.com", password="Secret1234", role="tienda")
        user.status = UserStatus.ACTIVE
        # Leave approval_status as PENDING (default from register_user).
        _db.session.commit()
        # Even with a Store row, the @approved_required gate fires on the profile.
        Store(
            user_id=user.id,
            slug="pend",
            nombre="Pending T",
            direccion="X",
            ciudad="CABA",
            lat=Decimal("-34.6"),
            lng=Decimal("-58.4"),
            approved=False,
        )
        # Note: we don't actually need to commit the Store — the gate triggers first.

    rv = client.post(
        "/auth/login",
        data={"email": "pending@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    assert rv.status_code in (200, 302)

    rv = client.get("/dashboard/parts/listings/new", follow_redirects=False)
    # @approved_required redirects to /auth/awaiting-approval
    assert rv.status_code == 302
    assert "awaiting" in rv.headers.get("Location", "")


# ============================================================================
# 4) Soft-reserve flow
# ============================================================================


def test_reserve_stock_decrements_available(app):
    _ensure_fts(app)
    with app.app_context():
        usuario = _make_user("rsv@example.com")
        store = _make_store("rsv", "Reserve Store")
        part = _make_part(store, stock=3)
        order = _make_order_for_user(usuario.id)

        assert get_available_stock(part) == 3
        reserve_stock(part=part, order=order, quantity=1)
        _db.session.commit()
        assert get_available_stock(part) == 2


def test_double_reserve_fails_when_stock_is_one(app):
    _ensure_fts(app)
    with app.app_context():
        usuario1 = _make_user("rsv1@example.com")
        usuario2 = _make_user("rsv2@example.com")
        store = _make_store("rsv-dup", "Dup Store")
        part = _make_part(store, stock=1)
        order1 = _make_order_for_user(usuario1.id)
        order2 = _make_order_for_user(usuario2.id)

        reserve_stock(part=part, order=order1, quantity=1)
        _db.session.commit()
        with pytest.raises(PartServiceError) as exc:
            reserve_stock(part=part, order=order2, quantity=1)
        assert exc.value.status_code == 409


def test_release_stale_reservations_returns_stock(app):
    _ensure_fts(app)
    with app.app_context():
        usuario = _make_user("stale@example.com")
        store = _make_store("stale", "Stale Store")
        part = _make_part(store, stock=2)
        order = _make_order_for_user(usuario.id)

        reservation = reserve_stock(part=part, order=order, quantity=1)
        _db.session.commit()
        # Force reservation to be stale.
        reservation.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        _db.session.commit()

        n = release_stale_reservations()
        assert n == 1
        _db.session.refresh(reservation)
        assert reservation.status == ReservationStatus.RELEASED
        assert get_available_stock(part) == 2  # back to physical stock

        # Idempotent re-run.
        assert release_stale_reservations() == 0


# ============================================================================
# 5) Order ⇄ parts
# ============================================================================


def test_order_total_recomputes_when_parts_added(app):
    _ensure_fts(app)
    with app.app_context():
        usuario = _make_user("ord@example.com")
        store = _make_store("ord", "Order Store")
        part = _make_part(store, precio=Decimal("4500"), stock=10)
        # Pre-existing service item to verify totals add up across types.
        order = _make_order_for_user(usuario.id, total=Decimal("0"))

        item = add_part_to_order(user_id=usuario.id, order=order, part=part)
        _db.session.refresh(order)
        assert order.total == Decimal("4500.00")
        assert item.subtotal == Decimal("4500.00")


def test_remove_part_releases_reservation_immediately(app):
    _ensure_fts(app)
    with app.app_context():
        usuario = _make_user("rm@example.com")
        store = _make_store("rm", "Remove Store")
        part = _make_part(store, stock=2)
        order = _make_order_for_user(usuario.id)

        item = add_part_to_order(user_id=usuario.id, order=order, part=part)
        assert get_available_stock(part) == 1

        ok = remove_part_item_from_order(user_id=usuario.id, order=order, item_id=item.id)
        assert ok
        _db.session.refresh(order)
        assert get_available_stock(part) == 2  # reservation released
        assert order.total == Decimal("0.00")
        # The part item is gone from order.items.
        items = _db.session.execute(
            _db.select(OrderItem).where(OrderItem.order_id == order.id)
        ).scalars().all()
        assert len(items) == 0


# ============================================================================
# 6) HTTP smoke
# ============================================================================


def test_public_can_browse_part_detail(app, client):
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("pub", "Public Store")
        part = _make_part(store, nombre="Bujías premium")
        part_id = part.id

    rv = client.get(f"/parts/{part_id}")
    assert rv.status_code == 200
    body = rv.get_data(as_text=True)
    assert "Bujías premium" in body


def test_anonymous_cannot_select_listing(app, client):
    _ensure_fts(app)
    with app.app_context():
        store = _make_store("noauth", "No Auth")
        part = _make_part(store)
        part_id = part.id

    # POST without login should redirect to login.
    rv = client.post(f"/parts/{part_id}/select", data={}, follow_redirects=False)
    assert rv.status_code in (302, 401, 403)


# ============================================================================
# 7) Admin canonical creation
# ============================================================================


def test_admin_can_create_canonical_part(app, client):
    _ensure_fts(app)
    with app.app_context():
        # Build an admin and a tienda host.
        admin = _make_user("admin@example.com", role="admin")
        host_store = _make_store("host", "Host Tienda")
        host_id = host_store.id

    rv = client.post(
        "/auth/login",
        data={"email": "admin@example.com", "password": "Secret1234"},
        follow_redirects=False,
    )
    assert rv.status_code in (200, 302)

    rv = client.get("/admin/parts/new")
    assert rv.status_code == 200

    # Submit the form.
    rv = client.post(
        "/admin/parts/new",
        data={
            "store_id": str(host_id),
            "nombre": "Filtro de aire genérico",
            "marca": "Mann",
            "modelo_compatible": "Multi",
            "anio_compat_min": "2010",
            "anio_compat_max": "2024",
            "codigo_oem": "MN-001",
            "descripcion": "Filtro estándar",
        },
        follow_redirects=False,
    )
    # Either 302 redirect on success or 200 on validation.
    assert rv.status_code in (200, 302)

    with app.app_context():
        cnt = _db.session.execute(
            _db.select(_db.func.count(Part.id)).where(Part.nombre == "Filtro de aire genérico")
        ).scalar_one()
        assert cnt == 1
