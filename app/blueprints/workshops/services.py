"""Workshop service layer — search (bbox + haversine), profile CRUD, registration."""
from __future__ import annotations

import re
import unicodedata
from decimal import Decimal
from typing import Iterable, Optional

from flask import abort
from sqlalchemy import or_
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import (
    ApprovalStatus,
    Service,
    User,
    Workshop,
    WorkshopProfile,
    workshop_services,
)
from app.utils.geo import bounding_box, geocode_address, haversine_km
from app.utils.images import ImageValidationError, save_image, delete_image


# --------- slug helpers ---------------------------------------------------- #


def _slugify(value: str) -> str:
    value = (value or "").strip().lower()
    value = unicodedata.normalize("NFKD", value)
    value = value.encode("ascii", "ignore").decode("ascii")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")
    return value[:96] or "taller"


def _unique_slug(base: str, *, exclude_id: Optional[int] = None) -> str:
    slug = _slugify(base)
    candidate = slug
    n = 2
    while True:
        existing = db.session.execute(
            db.select(Workshop).where(Workshop.slug == candidate)
        ).scalar_one_or_none()
        if not existing or (exclude_id and existing.id == exclude_id):
            return candidate
        candidate = f"{slug}-{n}"
        n += 1


# --------- read --------------------------------------------------------- #


def list_services() -> list[Service]:
    return list(db.session.execute(db.select(Service).order_by(Service.nombre)).scalars())


def get_workshop_by_slug(slug: str) -> Optional[Workshop]:
    return db.session.execute(
        db.select(Workshop).where(Workshop.slug == slug)
    ).scalar_one_or_none()


def get_workshop_for_user(user_id: int) -> Optional[Workshop]:
    return db.session.execute(
        db.select(Workshop).where(Workshop.user_id == user_id)
    ).scalar_one_or_none()


# --------- search --------------------------------------------------------- #


def _coerce_float(raw, default=None):
    try:
        return float(raw) if raw not in (None, "") else default
    except (TypeError, ValueError):
        return default


def search_workshops(
    *,
    query: Optional[str] = None,
    lat: Optional[float] = None,
    lng: Optional[float] = None,
    radius_km: float = 10.0,
    services: Optional[Iterable[str]] = None,
    min_rating: Optional[float] = None,
    sort: str = "distance_asc",
    page: int = 1,
    per_page: int = 20,
) -> dict:
    """Approved workshops only. Bbox SQL pre-filter + Python haversine post-filter."""
    radius_km = max(1.0, min(50.0, float(radius_km or 10)))

    stmt = db.select(Workshop).where(Workshop.approved == True)  # noqa: E712

    if lat is not None and lng is not None:
        lat_min, lat_max, lng_min, lng_max = bounding_box(lat, lng, radius_km)
        stmt = stmt.where(
            Workshop.lat.between(Decimal(str(lat_min)), Decimal(str(lat_max))),
            Workshop.lng.between(Decimal(str(lng_min)), Decimal(str(lng_max))),
        )

    if query:
        like = f"%{query.lower()}%"
        stmt = stmt.where(
            or_(
                db.func.lower(Workshop.nombre).like(like),
                db.func.lower(Workshop.descripcion).like(like),
                db.func.lower(Workshop.ciudad).like(like),
                db.func.lower(Workshop.barrio).like(like),
            )
        )

    if min_rating is not None:
        stmt = stmt.where(Workshop.rating_avg >= Decimal(str(min_rating)))

    service_list = [s for s in (services or []) if s]
    if service_list:
        stmt = (
            stmt.join(workshop_services, workshop_services.c.workshop_id == Workshop.id)
            .join(Service, Service.id == workshop_services.c.service_id)
            .where(Service.codigo.in_(service_list))
            .distinct()
        )

    rows: list[Workshop] = list(db.session.execute(stmt).scalars().unique())

    if lat is not None and lng is not None:
        annotated = []
        for w in rows:
            d = haversine_km(lat, lng, float(w.lat), float(w.lng))
            if d <= radius_km:
                annotated.append((w, d))
        if sort == "rating_desc":
            annotated.sort(key=lambda t: (-(float(t[0].rating_avg or 0)), t[1]))
        else:
            annotated.sort(key=lambda t: t[1])
        results = annotated
    else:
        if sort == "rating_desc":
            rows.sort(key=lambda w: -(float(w.rating_avg or 0)))
        results = [(w, None) for w in rows]

    total = len(results)
    start = max(0, (page - 1) * per_page)
    end = start + per_page
    page_items = results[start:end]

    return {
        "entries": page_items,  # list of (Workshop, distance_km|None) — keep clear of dict.items()
        "total": total,
        "page": page,
        "per_page": per_page,
        "has_geo": lat is not None and lng is not None,
    }


# --------- profile management -------------------------------------------- #


def _save_workshop_image(
    file_storage: Optional[FileStorage], workshop_id: int, kind: str
) -> Optional[str]:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    return save_image(
        file_storage.stream,
        subdir=f"workshops/{workshop_id}/{kind}",
        claimed_mime=file_storage.mimetype,
    )


def _attach_services(workshop: Workshop, service_ids: Iterable[int]) -> None:
    ids = [int(s) for s in (service_ids or [])]
    if not ids:
        workshop.services = []
        return
    services = list(
        db.session.execute(db.select(Service).where(Service.id.in_(ids))).scalars()
    )
    workshop.services = services


def upsert_workshop_profile(
    *,
    user: User,
    data: dict,
    logo: Optional[FileStorage] = None,
    banner: Optional[FileStorage] = None,
) -> Workshop:
    """Create or update the Workshop row owned by ``user``.

    The taller's account must already be approved (route enforces); we still
    persist the row even if ``approved=False`` so admin can review the data.
    """
    workshop = get_workshop_for_user(user.id)

    nombre = data["nombre"].strip()
    direccion = data["direccion"].strip()
    ciudad = data["ciudad"].strip()
    barrio = (data.get("barrio") or "").strip() or None
    telefono = (data.get("telefono") or "").strip() or None
    email = (data.get("email_negocio") or "").strip().lower() or None
    web = (data.get("web") or "").strip() or None
    descripcion = (data.get("descripcion") or "").strip() or None
    horarios = (data.get("horarios") or "").strip() or None
    cuit = (data.get("cuit") or "").strip() or None

    lat = data.get("lat")
    lng = data.get("lng")
    if lat in (None, "") or lng in (None, ""):
        coords = geocode_address(f"{direccion}, {ciudad}, Perú")
        if coords is None:
            # Fallback: Lima centroid so we can still save (admin may fix).
            coords = (-12.0464, -77.0428)
        lat, lng = coords

    service_ids = data.get("services") or []

    if workshop is None:
        workshop = Workshop(
            user_id=user.id,
            slug=_unique_slug(nombre),
            nombre=nombre,
            direccion=direccion,
            ciudad=ciudad,
            barrio=barrio,
            telefono=telefono,
            email=email,
            web=web,
            descripcion=descripcion,
            horario_json=horarios,
            cuit=cuit,
            lat=Decimal(str(lat)),
            lng=Decimal(str(lng)),
            approved=True,  # already-approved taller-user gets approved listing.
        )
        db.session.add(workshop)
        db.session.flush()
    else:
        if workshop.nombre != nombre:
            workshop.slug = _unique_slug(nombre, exclude_id=workshop.id)
        workshop.nombre = nombre
        workshop.direccion = direccion
        workshop.ciudad = ciudad
        workshop.barrio = barrio
        workshop.telefono = telefono
        workshop.email = email
        workshop.web = web
        workshop.descripcion = descripcion
        workshop.horario_json = horarios
        workshop.cuit = cuit
        workshop.lat = Decimal(str(lat))
        workshop.lng = Decimal(str(lng))

    _attach_services(workshop, service_ids)

    # Photos — best-effort; ImageValidationError bubbles up to the route.
    if logo and getattr(logo, "filename", ""):
        old = workshop.logo_path
        new_path = _save_workshop_image(logo, workshop.id, "logo")
        if new_path:
            workshop.logo_path = new_path
            if old and old != new_path:
                delete_image(old)

    if banner and getattr(banner, "filename", ""):
        old = workshop.banner_path
        new_path = _save_workshop_image(banner, workshop.id, "banner")
        if new_path:
            workshop.banner_path = new_path
            if old and old != new_path:
                delete_image(old)

    db.session.commit()
    return workshop
