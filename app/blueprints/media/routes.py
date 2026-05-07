"""Permission-checked file serving for instance/uploads/.

Only the owner (or staff/admin) can access vehicle / quote photos.
Workshop logo + banner are public (a workshop's listing is public).
"""
from __future__ import annotations

from pathlib import Path

from flask import abort, current_app, send_from_directory
from flask_login import current_user

from app.blueprints.media import bp
from app.extensions import db
from app.models import Part, QuoteRequest, QuoteRequestTarget, Role, Store, Vehicle, Workshop


def _is_admin(user) -> bool:
    if not user.is_authenticated:
        return False
    return user.role == Role.ADMIN or getattr(user.role, "value", str(user.role)) == "admin"


def _check_vehicle_access(parts: list[str]) -> None:
    # parts looks like: ['vehicles', '<owner_id>', '<vehicle_id>', '<file>.jpg']
    if len(parts) < 4:
        abort(404)
    try:
        vehicle_id = int(parts[2])
    except (TypeError, ValueError):
        abort(404)
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle:
        abort(404)
    if current_user.is_authenticated and (
        current_user.id == vehicle.owner_id or _is_admin(current_user)
    ):
        return
    abort(403)


def _check_workshop_access(parts: list[str]) -> None:
    # workshops/<workshop_id>/<file> — public read for approved workshops; owner/admin always.
    if len(parts) < 3:
        abort(404)
    try:
        workshop_id = int(parts[1])
    except (TypeError, ValueError):
        abort(404)
    workshop = db.session.get(Workshop, workshop_id)
    if not workshop:
        abort(404)
    if workshop.approved:
        return
    if not current_user.is_authenticated:
        abort(403)
    if current_user.id == workshop.user_id or _is_admin(current_user):
        return
    abort(403)


def _check_parts_access(parts: list[str]) -> None:
    # parts/<store_id>/<file> — public read for active part listings (anyone can browse).
    # Owners (the store user) and admins always have access regardless of active flag.
    if len(parts) < 3:
        abort(404)
    try:
        store_id = int(parts[1])
    except (TypeError, ValueError):
        abort(404)
    store = db.session.get(Store, store_id)
    if not store:
        abort(404)
    # If the URL points at a still-active part, it's public (catalog).
    if current_user.is_authenticated and (
        _is_admin(current_user) or current_user.id == store.user_id
    ):
        return
    # Public access: cheap check — store is approved and at least one active part exists.
    if store.approved:
        any_active = db.session.execute(
            db.select(Part.id).where(Part.store_id == store.id, Part.active == True).limit(1)  # noqa: E712
        ).scalar_one_or_none()
        if any_active is not None:
            return
    abort(403)


def _check_quote_access(parts: list[str]) -> None:
    # quotes/<owner_id>/<request_id>/<file> — owner or any TARGETED workshop user (or admin).
    if len(parts) < 4:
        abort(404)
    try:
        request_id = int(parts[2])
    except (TypeError, ValueError):
        abort(404)
    qr = db.session.get(QuoteRequest, request_id)
    if not qr:
        abort(404)
    if not current_user.is_authenticated:
        abort(403)
    if _is_admin(current_user) or current_user.id == qr.user_id:
        return
    # Allow taller user whose workshop is targeted by this request.
    workshop = db.session.execute(
        db.select(Workshop).where(Workshop.user_id == current_user.id)
    ).scalar_one_or_none()
    if not workshop:
        abort(403)
    target = db.session.execute(
        db.select(QuoteRequestTarget).where(
            QuoteRequestTarget.request_id == qr.id,
            QuoteRequestTarget.workshop_id == workshop.id,
        )
    ).scalar_one_or_none()
    if not target:
        abort(403)


@bp.get("/<path:path>")
def serve(path: str):
    safe = path.replace("\\", "/").strip("/")
    if ".." in safe.split("/"):
        abort(404)
    parts = safe.split("/")

    # Handle "uploads/..." prefix transparently — DB stores with prefix.
    if parts and parts[0] == "uploads":
        parts = parts[1:]

    if not parts:
        abort(404)

    domain = parts[0]
    if domain == "vehicles":
        _check_vehicle_access(parts)
    elif domain == "workshops":
        _check_workshop_access(parts)
    elif domain == "quotes":
        _check_quote_access(parts)
    elif domain == "parts":
        _check_parts_access(parts)
    else:
        abort(404)

    instance_uploads = Path(current_app.instance_path) / "uploads"
    return send_from_directory(instance_uploads, "/".join(parts), conditional=True)
