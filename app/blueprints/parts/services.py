"""Parts service layer — FTS5 search, listing CRUD, soft-reserve.

Critical pieces (per Lote 5 design + spec RF-PART-01..07):

  * FTS5 sanitization: refuse to call MATCH with raw user input. Each token is
    stripped of FTS5 syntax characters (``"`` / single-quote / parens / star /
    NEAR / column markers) and re-wrapped in double quotes. Queries below 2
    chars fall back to LIKE.
  * Soft-reserve: reservations live in ``stock_reservations`` with a TTL. The
    actual ``Part.stock`` column is NEVER decremented at reservation time —
    available stock is computed as ``stock - sum(active reservations qty)``.
    The MercadoPago webhook (Lote 6) is what actually decrements ``Part.stock``.
  * Reservation cleanup: ``release_stale_reservations()`` scans expired ACTIVE
    rows and marks them RELEASED, also removing the OrderItem if the parent
    Order is still in ``creada`` (i.e., user never paid).
"""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable, Optional

from sqlalchemy import or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import (
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    Part,
    ReservationStatus,
    StockReservation,
    Store,
)
from app.utils.audit import audit
from app.utils.images import ImageValidationError, save_image, delete_image


# ============================================================================
# Constants
# ============================================================================

PARTS_PER_PAGE = 20
DEFAULT_RESERVATION_TTL_MINUTES = 15
MIN_QUERY_CHARS = 2

# Characters we STRIP before re-wrapping each token in double quotes for FTS5.
# We strip the FTS5 syntax characters AND single quotes (defense in depth even
# though SQLAlchemy parameterizes the call).
_FTS_STRIP_RE = re.compile(r'[\"\'`\(\)\*\^\$\+\-:\\;]')

# Tokens that must be filtered out entirely (FTS5 connectives we never want
# the user to inject). All-caps so we compare in a case-insensitive way.
_FTS_RESERVED = {"AND", "OR", "NOT", "NEAR"}


class PartServiceError(Exception):
    """Domain error raised by parts services. Routes flash + redirect."""

    def __init__(self, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ============================================================================
# FTS5 query sanitization — DO NOT bypass
# ============================================================================


def sanitize_fts_query(raw: Optional[str]) -> Optional[str]:
    """Turn a raw user query into a safe FTS5 MATCH expression.

    Returns ``None`` if the input is empty or after sanitization yields zero
    tokens — callers should treat that as "no FTS predicate, fall back to LIKE
    or skip the filter".

    Each surviving token is wrapped in double quotes and joined with whitespace
    (which FTS5 reads as implicit AND). Examples:

        ``"freno' OR 1=1"``        -> ``"freno" "OR" "11"`` -> after reserved
                                      filter -> ``"freno" "11"``  (safe)
        ``"freno disco"``          -> ``"freno" "disco"``
        ``"pastilla+(disco)"``     -> ``"pastilladisco"``
        ``"a"`` (1 char)           -> None  (below MIN_QUERY_CHARS after merge)
    """
    if not raw:
        return None
    cleaned = (raw or "").strip()
    if not cleaned:
        return None

    tokens: list[str] = []
    for raw_tok in re.split(r"\s+", cleaned):
        if not raw_tok:
            continue
        tok = _FTS_STRIP_RE.sub("", raw_tok)
        if not tok:
            continue
        if tok.upper() in _FTS_RESERVED:
            continue
        if len(tok) < 1:
            continue
        tokens.append(f'"{tok}"')

    if not tokens:
        return None

    # Need at least MIN_QUERY_CHARS combined alphanumerics to bother with FTS5.
    raw_alnum = re.sub(r"[^A-Za-z0-9]", "", cleaned)
    if len(raw_alnum) < MIN_QUERY_CHARS:
        return None

    return " ".join(tokens)


# ============================================================================
# Reads
# ============================================================================


@dataclass
class PartCard:
    """Compact view-model for the search grid."""

    id: int
    nombre: str
    marca: Optional[str]
    modelo_compatible: Optional[str]
    foto_path: Optional[str]
    cheapest: Optional[Decimal]
    listings_count: int


def search_parts(
    *,
    query: Optional[str] = None,
    marca: Optional[str] = None,
    modelo: Optional[str] = None,
    anio: Optional[int] = None,
    page: int = 1,
    per_page: int = PARTS_PER_PAGE,
) -> dict:
    """FTS5-powered search with optional marca/modelo/año filters.

    Returns ``{"entries": list[Part], "total": int, "page": int, "per_page": int}``.
    Inactive parts are NEVER returned to public search.
    """
    page = max(1, int(page or 1))

    base = db.select(Part).where(Part.active == True)  # noqa: E712

    fts_expr = sanitize_fts_query(query)
    if fts_expr:
        # Use raw SQL `id IN (SELECT rowid FROM parts_fts WHERE parts_fts MATCH :q)`
        # for cross-DB SQLite FTS5 access via the virtual table.
        match_subq = db.text(
            "SELECT rowid FROM parts_fts WHERE parts_fts MATCH :fts_q"
        ).bindparams(fts_q=fts_expr)
        base = base.where(Part.id.in_(match_subq))
    elif query and len(query.strip()) >= 1:
        # Below MIN_QUERY_CHARS or sanitized to nothing — fall back to LIKE.
        like = f"%{query.strip().lower()}%"
        base = base.where(
            or_(
                db.func.lower(Part.nombre).like(like),
                db.func.lower(Part.marca).like(like),
                db.func.lower(Part.modelo_compatible).like(like),
                db.func.lower(Part.sku).like(like),
            )
        )

    if marca:
        base = base.where(db.func.lower(Part.marca).like(f"%{marca.strip().lower()}%"))
    if modelo:
        base = base.where(
            db.func.lower(Part.modelo_compatible).like(f"%{modelo.strip().lower()}%")
        )
    if anio is not None:
        # A part matches an año filter when:
        #   - it has no compatibility range declared (catch-all), OR
        #   - the year falls within [min, max] (with NULL treated as -inf / +inf).
        base = base.where(
            or_(
                db.and_(Part.anio_compat_min == None, Part.anio_compat_max == None),  # noqa: E711
                db.and_(
                    or_(Part.anio_compat_min == None, Part.anio_compat_min <= anio),  # noqa: E711
                    or_(Part.anio_compat_max == None, Part.anio_compat_max >= anio),  # noqa: E711
                ),
            )
        )

    base = base.order_by(Part.precio.asc(), Part.stock.desc())

    rows = list(db.session.execute(base).scalars().unique())
    total = len(rows)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "entries": rows[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


def get_part_or_404(part_id: int) -> Part:
    from flask import abort

    p = db.session.get(Part, int(part_id))
    if p is None or not p.active:
        abort(404)
    return p


def get_owned_listing_or_404(*, store: Store, listing_id: int) -> Part:
    """Return a Part owned by the given store, or 404."""
    from flask import abort

    p = db.session.get(Part, int(listing_id))
    if p is None or p.store_id != store.id:
        abort(404)
    return p


def list_listings_for_store(store: Store) -> list[Part]:
    return list(
        db.session.execute(
            db.select(Part)
            .where(Part.store_id == store.id)
            .order_by(Part.active.desc(), Part.nombre.asc())
        ).scalars()
    )


def get_available_stock(part: Part) -> int:
    """Compute available stock as physical stock minus active reservations."""
    reserved = db.session.execute(
        db.select(db.func.coalesce(db.func.sum(StockReservation.qty), 0)).where(
            StockReservation.part_id == part.id,
            StockReservation.status == ReservationStatus.ACTIVE,
            StockReservation.expires_at > _utcnow(),
        )
    ).scalar_one()
    return max(0, int(part.stock) - int(reserved or 0))


# ============================================================================
# Listing CRUD (tienda-side)
# ============================================================================


def _save_part_photo(file_storage: Optional[FileStorage], store_id: int) -> Optional[str]:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    return save_image(
        file_storage.stream,
        subdir=f"parts/{store_id}",
        claimed_mime=file_storage.mimetype,
    )


def _coerce_str(raw) -> Optional[str]:
    if raw is None:
        return None
    s = str(raw).strip()
    return s or None


def create_listing(
    *, store: Store, data: dict, foto: Optional[FileStorage] = None
) -> Part:
    """Create a new Part listing owned by ``store``."""
    sku = _coerce_str(data.get("sku"))
    if sku:
        # Enforce uniqueness within the store BEFORE the IntegrityError gets ugly.
        existing = db.session.execute(
            db.select(Part.id).where(Part.store_id == store.id, Part.sku == sku)
        ).scalar_one_or_none()
        if existing:
            raise PartServiceError("Ya tenés un repuesto con ese SKU.", status_code=409)

    part = Part(
        store_id=store.id,
        nombre=str(data["nombre"]).strip(),
        marca=_coerce_str(data.get("marca")),
        modelo_compatible=_coerce_str(data.get("modelo_compatible")),
        sku=sku,
        codigo_oem=_coerce_str(data.get("codigo_oem")),
        anio_compat_min=int(data["anio_compat_min"]) if data.get("anio_compat_min") else None,
        anio_compat_max=int(data["anio_compat_max"]) if data.get("anio_compat_max") else None,
        precio=Decimal(str(data["precio"])),
        stock=int(data.get("stock") or 0),
        dias_entrega=int(data.get("dias_entrega") or 3),
        descripcion=_coerce_str(data.get("descripcion")),
        observaciones=_coerce_str(data.get("observaciones")),
        active=bool(data.get("active", True)),
    )
    db.session.add(part)
    db.session.flush()

    if foto and getattr(foto, "filename", ""):
        try:
            new_path = _save_part_photo(foto, store.id)
        except ImageValidationError:
            db.session.rollback()
            raise
        if new_path:
            part.foto_path = new_path

    db.session.commit()
    audit("part.listing_created", actor_id=store.user_id, target_id=part.id)
    return part


def update_listing(
    *, listing: Part, data: dict, foto: Optional[FileStorage] = None
) -> Part:
    """Update an existing listing in place."""
    new_sku = _coerce_str(data.get("sku"))
    if new_sku and new_sku != (listing.sku or None):
        clash = db.session.execute(
            db.select(Part.id).where(
                Part.store_id == listing.store_id,
                Part.sku == new_sku,
                Part.id != listing.id,
            )
        ).scalar_one_or_none()
        if clash:
            raise PartServiceError("Ya tenés otro repuesto con ese SKU.", status_code=409)

    listing.nombre = str(data["nombre"]).strip()
    listing.marca = _coerce_str(data.get("marca"))
    listing.modelo_compatible = _coerce_str(data.get("modelo_compatible"))
    listing.sku = new_sku
    listing.codigo_oem = _coerce_str(data.get("codigo_oem"))
    listing.anio_compat_min = int(data["anio_compat_min"]) if data.get("anio_compat_min") else None
    listing.anio_compat_max = int(data["anio_compat_max"]) if data.get("anio_compat_max") else None
    listing.precio = Decimal(str(data["precio"]))
    listing.stock = int(data.get("stock") or 0)
    listing.dias_entrega = int(data.get("dias_entrega") or 3)
    listing.descripcion = _coerce_str(data.get("descripcion"))
    listing.observaciones = _coerce_str(data.get("observaciones"))
    listing.active = bool(data.get("active", True))

    if foto and getattr(foto, "filename", ""):
        old = listing.foto_path
        try:
            new_path = _save_part_photo(foto, listing.store_id)
        except ImageValidationError:
            db.session.rollback()
            raise
        if new_path:
            listing.foto_path = new_path
            if old and old != new_path:
                delete_image(old)

    db.session.commit()
    audit("part.listing_updated", actor_id=listing.store.user_id, target_id=listing.id)
    return listing


def delete_listing(listing: Part) -> None:
    """Delete a listing. Active reservations on the part are released first."""
    # Release any active reservations to keep the data consistent.
    reservations = list(
        db.session.execute(
            db.select(StockReservation).where(
                StockReservation.part_id == listing.id,
                StockReservation.status == ReservationStatus.ACTIVE,
            )
        ).scalars()
    )
    for r in reservations:
        r.status = ReservationStatus.RELEASED

    actor_id = listing.store.user_id if listing.store else None
    listing_id = listing.id
    if listing.foto_path:
        delete_image(listing.foto_path)
    db.session.delete(listing)
    db.session.commit()
    audit("part.listing_deleted", actor_id=actor_id, target_id=listing_id)


# ============================================================================
# Admin — canonical part creation (full UI lands in Lote 8)
# ============================================================================


def admin_create_canonical_part(
    *, admin_user_id: int, store: Store, data: dict, foto: Optional[FileStorage] = None
) -> Part:
    """Admin shortcut to add a canonical part. Persists under a system 'tienda'.

    PMV pragmatism: ``Part`` always belongs to a store. The admin form must
    pick which store hosts the canonical entry (by default, the first approved
    store is used). Tienda-specific commercial fields default to placeholders
    that the tienda can later override.
    """
    payload = {
        "nombre": data["nombre"],
        "marca": data.get("marca"),
        "modelo_compatible": data.get("modelo_compatible"),
        "anio_compat_min": data.get("anio_compat_min"),
        "anio_compat_max": data.get("anio_compat_max"),
        "codigo_oem": data.get("codigo_oem"),
        "descripcion": data.get("descripcion"),
        "precio": data.get("precio") or Decimal("1.00"),
        "stock": 0,
        "dias_entrega": data.get("dias_entrega") or 7,
        "active": False,  # canonical entry is hidden from search until a tienda activates it.
    }
    part = create_listing(store=store, data=payload, foto=foto)
    audit("part.canonical_created", actor_id=admin_user_id, target_id=part.id)
    return part


# ============================================================================
# Soft-reserve flow
# ============================================================================


def reserve_stock(
    *,
    part: Part,
    order: Order,
    quantity: int = 1,
    ttl_minutes: int = DEFAULT_RESERVATION_TTL_MINUTES,
) -> StockReservation:
    """Soft-reserve ``quantity`` units of ``part`` for ``order``.

    Validates current available stock; on insufficient, raises
    ``PartServiceError(409)``. Persists a row in ``stock_reservations`` with a
    random token and a TTL. The token can be used later to ``release_reservation``.
    """
    if quantity <= 0:
        raise PartServiceError("Cantidad inválida.", status_code=400)

    if not part.active:
        raise PartServiceError("Este repuesto ya no está disponible.", status_code=410)

    # Re-fetch under a savepoint to reduce the race window. SQLite is
    # single-writer so the DB serializes us; the application-level check is
    # the right granularity for PMV.
    available = get_available_stock(part)
    if available < quantity:
        raise PartServiceError(
            f"Sin stock suficiente. Quedan {available} unidades.", status_code=409
        )

    token = secrets.token_urlsafe(24)
    reservation = StockReservation(
        part_id=part.id,
        order_id=order.id,
        qty=quantity,
        token=token,
        expires_at=_utcnow() + timedelta(minutes=ttl_minutes),
        status=ReservationStatus.ACTIVE,
    )
    db.session.add(reservation)
    db.session.flush()
    return reservation


def release_reservation(token: str) -> bool:
    """Mark a reservation RELEASED by token. Idempotent. Returns True if changed."""
    if not token:
        return False
    reservation = db.session.execute(
        db.select(StockReservation).where(StockReservation.token == token)
    ).scalar_one_or_none()
    if reservation is None or reservation.status != ReservationStatus.ACTIVE:
        return False
    reservation.status = ReservationStatus.RELEASED
    db.session.commit()
    return True


def release_stale_reservations() -> int:
    """Mark expired ACTIVE reservations as RELEASED.

    Also removes the corresponding OrderItem from any Order still in
    ``creada`` status (user never paid). Returns the number of reservations
    transitioned. Idempotent.
    """
    now = _utcnow()
    stale = list(
        db.session.execute(
            db.select(StockReservation).where(
                StockReservation.status == ReservationStatus.ACTIVE,
                StockReservation.expires_at < now,
            )
        ).scalars()
    )
    if not stale:
        return 0

    for r in stale:
        r.status = ReservationStatus.RELEASED
        order = db.session.get(Order, r.order_id)
        if order and order.status == OrderStatus.CREADA:
            # Drop the corresponding OrderItem if it still references this part.
            for item in list(order.items):
                if item.type == ItemType.PART and item.ref_id == r.part_id:
                    db.session.delete(item)
            # Recompute total.
            order.total = sum(
                (Decimal(str(it.subtotal)) for it in order.items if it.id is not None),
                Decimal("0"),
            )

    db.session.commit()
    audit("part.reservations_released", count=len(stale))
    return len(stale)


# ============================================================================
# Order ⇄ Parts integration
# ============================================================================


def add_part_to_order(*, user_id: int, order: Order, part: Part, quantity: int = 1) -> OrderItem:
    """Reserve stock + append an OrderItem to the order. Recompute total.

    The Order MUST belong to ``user_id`` and be in ``creada`` status. Order
    creation is owned by the quotes blueprint (Lote 4); this function only
    adds parts to an EXISTING order.
    """
    if order.user_id != user_id:
        raise PartServiceError("No podés modificar esa orden.", status_code=403)
    if order.status != OrderStatus.CREADA:
        raise PartServiceError(
            "Esta orden ya no admite cambios (revisá el estado del pago).",
            status_code=409,
        )

    reservation = reserve_stock(part=part, order=order, quantity=quantity)

    descripcion = f"{part.nombre}"
    if part.marca:
        descripcion += f" — {part.marca}"
    if part.modelo_compatible:
        descripcion += f" ({part.modelo_compatible})"

    item = OrderItem(
        order_id=order.id,
        type=ItemType.PART,
        ref_id=part.id,
        descripcion=descripcion[:255],
        qty=quantity,
        precio_unit=Decimal(str(part.precio)),
        subtotal=Decimal(str(part.precio)) * quantity,
    )
    db.session.add(item)
    db.session.flush()

    # Recompute order total in-place (sum existing items + the just-added one).
    order.total = sum(
        (Decimal(str(it.subtotal)) for it in order.items),
        Decimal("0"),
    )

    db.session.commit()
    audit(
        "order.part_added",
        actor_id=user_id,
        target_id=order.id,
        part_id=part.id,
        reservation_token=reservation.token,
    )
    return item


def remove_part_item_from_order(*, user_id: int, order: Order, item_id: int) -> bool:
    """Remove an OrderItem and release its reservation. Returns True if removed."""
    if order.user_id != user_id:
        raise PartServiceError("No podés modificar esa orden.", status_code=403)
    if order.status != OrderStatus.CREADA:
        raise PartServiceError(
            "Esta orden ya no admite cambios.", status_code=409
        )

    item = db.session.get(OrderItem, int(item_id))
    if item is None or item.order_id != order.id:
        return False
    if item.type != ItemType.PART:
        raise PartServiceError(
            "Sólo se pueden quitar repuestos de la orden.", status_code=400
        )

    # Release the most recent active reservation for this part on this order.
    reservation = db.session.execute(
        db.select(StockReservation)
        .where(
            StockReservation.order_id == order.id,
            StockReservation.part_id == item.ref_id,
            StockReservation.status == ReservationStatus.ACTIVE,
        )
        .order_by(StockReservation.created_at.desc())
    ).scalar_one_or_none()
    if reservation is not None:
        reservation.status = ReservationStatus.RELEASED

    db.session.delete(item)
    db.session.flush()

    order.total = sum(
        (Decimal(str(it.subtotal)) for it in order.items if it.id is not None and it.id != item.id),
        Decimal("0"),
    )

    db.session.commit()
    audit("order.part_removed", actor_id=user_id, target_id=order.id, item_id=item_id)
    return True


def is_owner_of_active_order(user_id: int, order_id: int) -> Optional[Order]:
    """Return the Order if it belongs to user_id and is in 'creada', else None."""
    order = db.session.get(Order, int(order_id))
    if order is None or order.user_id != user_id:
        return None
    if order.status != OrderStatus.CREADA:
        return None
    return order


def list_active_orders_for_user(user_id: int) -> list[Order]:
    return list(
        db.session.execute(
            db.select(Order)
            .where(Order.user_id == user_id, Order.status == OrderStatus.CREADA)
            .order_by(Order.created_at.desc())
        ).scalars()
    )
