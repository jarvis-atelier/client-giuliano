"""Vehicle service layer — ownership-enforced CRUD + photo handling."""
from __future__ import annotations

from typing import Iterable, Optional

from flask import abort
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import Vehicle
from app.models.enums import Combustible, Transmision
from app.utils.images import ImageValidationError, delete_image, save_image


def list_user_vehicles(user_id: int) -> list[Vehicle]:
    return list(
        db.session.execute(
            db.select(Vehicle)
            .where(Vehicle.owner_id == user_id, Vehicle.deleted == False)  # noqa: E712
            .order_by(Vehicle.created_at.desc())
        )
        .scalars()
    )


def get_owned_vehicle_or_404(user_id: int, vehicle_id: int) -> Vehicle:
    vehicle = db.session.get(Vehicle, vehicle_id)
    if not vehicle or vehicle.deleted or vehicle.owner_id != user_id:
        abort(404)
    return vehicle


def _coerce_enum(enum_cls, raw):
    if not raw:
        return None
    if isinstance(raw, enum_cls):
        return raw
    try:
        return enum_cls(str(raw))
    except ValueError:
        return None


def _save_photo(file_storage: Optional[FileStorage], owner_id: int, vehicle_id: int) -> Optional[str]:
    if not file_storage or not getattr(file_storage, "filename", ""):
        return None
    subdir = f"vehicles/{owner_id}/{vehicle_id}"
    return save_image(
        file_storage.stream,
        subdir=subdir,
        claimed_mime=file_storage.mimetype,
    )


def create_vehicle(*, owner_id: int, data: dict, photo: Optional[FileStorage] = None) -> Vehicle:
    vehicle = Vehicle(
        owner_id=owner_id,
        marca=data["marca"].strip(),
        modelo=data["modelo"].strip(),
        anio=int(data["anio"]),
        kilometraje=data.get("kilometraje"),
        patente=(data.get("patente") or None),
        color=(data.get("color") or None),
        combustible=_coerce_enum(Combustible, data.get("combustible")),
        transmision=_coerce_enum(Transmision, data.get("transmision")),
        proxima_revision=data.get("proxima_revision"),
        ultimo_aceite_km=data.get("ultimo_aceite_km"),
        presion_psi=data.get("presion_psi"),
        notas=(data.get("notas") or None),
    )
    db.session.add(vehicle)
    db.session.flush()  # need vehicle.id for the photo path

    if photo and getattr(photo, "filename", ""):
        try:
            vehicle.foto_path = _save_photo(photo, owner_id, vehicle.id)
        except ImageValidationError:
            db.session.rollback()
            raise

    db.session.commit()
    return vehicle


def update_vehicle(
    vehicle: Vehicle, *, data: dict, photo: Optional[FileStorage] = None
) -> Vehicle:
    vehicle.marca = data["marca"].strip()
    vehicle.modelo = data["modelo"].strip()
    vehicle.anio = int(data["anio"])
    vehicle.kilometraje = data.get("kilometraje")
    vehicle.patente = data.get("patente") or None
    vehicle.color = data.get("color") or None
    vehicle.combustible = _coerce_enum(Combustible, data.get("combustible"))
    vehicle.transmision = _coerce_enum(Transmision, data.get("transmision"))
    vehicle.proxima_revision = data.get("proxima_revision")
    vehicle.ultimo_aceite_km = data.get("ultimo_aceite_km")
    vehicle.presion_psi = data.get("presion_psi")
    vehicle.notas = data.get("notas") or None

    if photo and getattr(photo, "filename", ""):
        old = vehicle.foto_path
        try:
            new_path = _save_photo(photo, vehicle.owner_id, vehicle.id)
        except ImageValidationError:
            db.session.rollback()
            raise
        if new_path:
            vehicle.foto_path = new_path
            if old and old != new_path:
                delete_image(old)

    db.session.commit()
    return vehicle


def delete_vehicle(vehicle: Vehicle) -> None:
    """Soft-delete a vehicle (preserves history for any open quote/order references).

    Per spec RF-VEH-04 we keep the row but flag it; if downstream models forbid
    delete due to open references, that block surfaces here at commit time.
    """
    vehicle.deleted = True
    db.session.commit()
