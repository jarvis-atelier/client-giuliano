"""Vehicles blueprint tests — CRUD, ownership, image upload validation, soft-delete."""
import io

import pytest
from PIL import Image

from app.blueprints.auth.services import register_user
from app.extensions import db as _db
from app.models import Vehicle


# ---------- helpers -------------------------------------------------------- #


def _png_bytes(size=(400, 300), color="red") -> bytes:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_user(email="dueno@example.com", role="usuario", password="Secret1234"):
    return register_user(email=email, password=password, role=role)


def _login(client, email, password="Secret1234"):
    return client.post("/auth/login", data={"email": email, "password": password}, follow_redirects=False)


def _logout(client):
    client.post("/auth/logout")


def _post_new_vehicle(client, **overrides):
    data = {
        "marca": "Toyota",
        "modelo": "Corolla",
        "anio": "2018",
        "kilometraje": "120000",
        "patente": "AB123CD",
    }
    data.update({k: v for k, v in overrides.items() if v is not None})
    return client.post("/vehicles/new", data=data, content_type="multipart/form-data", follow_redirects=False)


# ---------- ownership / CRUD ---------------------------------------------- #


def test_anonymous_redirected_from_garage(client):
    res = client.get("/vehicles/", follow_redirects=False)
    assert res.status_code == 302
    assert "/auth/login" in res.headers["Location"]


def test_create_vehicle_happy_path(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client)
    assert res.status_code == 302, res.data
    location = res.headers["Location"]
    assert "/vehicles/" in location
    rows = list(_db.session.execute(_db.select(Vehicle).where(Vehicle.owner_id == user.id)).scalars())
    assert len(rows) == 1
    assert rows[0].marca == "Toyota"
    assert rows[0].patente == "AB123CD"


def test_garage_lists_only_my_vehicles(client, db):
    a = _create_user(email="a@example.com")
    b = _create_user(email="b@example.com")

    _login(client, a.email)
    _post_new_vehicle(client, marca="Ford", modelo="Fiesta")
    _logout(client)

    _login(client, b.email)
    _post_new_vehicle(client, marca="Renault", modelo="Clio")
    res = client.get("/vehicles/")
    body = res.get_data(as_text=True)
    assert "Renault" in body
    assert "Ford" not in body


def test_foreign_user_cannot_view_vehicle(client, db):
    a = _create_user(email="a@example.com")
    b = _create_user(email="b@example.com")
    _login(client, a.email)
    _post_new_vehicle(client)
    a_vehicle = _db.session.execute(_db.select(Vehicle)).scalar_one()
    _logout(client)

    _login(client, b.email)
    res = client.get(f"/vehicles/{a_vehicle.id}", follow_redirects=False)
    assert res.status_code == 404


def test_foreign_user_cannot_edit_vehicle(client, db):
    a = _create_user(email="a@example.com")
    b = _create_user(email="b@example.com")
    _login(client, a.email)
    _post_new_vehicle(client)
    a_vehicle = _db.session.execute(_db.select(Vehicle)).scalar_one()
    _logout(client)

    _login(client, b.email)
    res = client.post(
        f"/vehicles/{a_vehicle.id}/edit",
        data={"marca": "Hacked", "modelo": "X", "anio": "2020"},
        follow_redirects=False,
    )
    assert res.status_code == 404


def test_owner_can_edit_vehicle(client, db):
    user = _create_user()
    _login(client, user.email)
    _post_new_vehicle(client)
    vehicle = _db.session.execute(_db.select(Vehicle)).scalar_one()
    res = client.post(
        f"/vehicles/{vehicle.id}/edit",
        data={
            "marca": "Toyota",
            "modelo": "Hilux",
            "anio": "2020",
            "kilometraje": "60000",
            "patente": "AB123CD",
        },
        follow_redirects=False,
    )
    assert res.status_code == 302
    _db.session.refresh(vehicle)
    assert vehicle.modelo == "Hilux"
    assert vehicle.anio == 2020


def test_soft_delete(client, db):
    user = _create_user()
    _login(client, user.email)
    _post_new_vehicle(client)
    vehicle = _db.session.execute(_db.select(Vehicle)).scalar_one()
    res = client.post(f"/vehicles/{vehicle.id}/delete", follow_redirects=False)
    assert res.status_code == 302
    _db.session.refresh(vehicle)
    assert vehicle.deleted is True
    # Listing no longer shows it.
    list_res = client.get("/vehicles/")
    assert b"Toyota" not in list_res.data


# ---------- validations --------------------------------------------------- #


def test_patente_argentina_accepted(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client, patente="AB123CD")
    assert res.status_code == 302


def test_patente_argentina_old_format(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client, patente="ABC123")
    assert res.status_code == 302


def test_patente_extranjera_bypass(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client, patente="ABC1234", patente_extranjera="y")
    assert res.status_code == 302


def test_patente_invalid_rejected(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client, patente="invalid!")
    assert res.status_code == 200
    assert b"Patente inv" in res.data


def test_anio_out_of_range_rejected(client, db):
    user = _create_user()
    _login(client, user.email)
    res = _post_new_vehicle(client, anio="1800")
    assert res.status_code == 200


# ---------- image upload --------------------------------------------------- #


def test_image_upload_happy_path(client, db, tmp_path):
    user = _create_user()
    _login(client, user.email)
    png = _png_bytes()
    data = {
        "marca": "Honda", "modelo": "Civic", "anio": "2019",
        "foto": (io.BytesIO(png), "car.png", "image/png"),
    }
    res = client.post("/vehicles/new", data=data, content_type="multipart/form-data", follow_redirects=False)
    assert res.status_code == 302, res.data
    vehicle = _db.session.execute(_db.select(Vehicle)).scalar_one()
    assert vehicle.foto_path is not None
    assert vehicle.foto_path.endswith(".jpg")  # always re-encoded as JPEG


def test_image_upload_rejects_non_image(client, db):
    user = _create_user()
    _login(client, user.email)
    fake = b"<?php echo 'pwn'; ?>"
    data = {
        "marca": "Honda", "modelo": "Civic", "anio": "2019",
        "foto": (io.BytesIO(fake), "evil.jpg", "image/jpeg"),
    }
    res = client.post("/vehicles/new", data=data, content_type="multipart/form-data", follow_redirects=False)
    # Either form-level rejection (200) or service-level rejection (400)
    assert res.status_code in (200, 400)
    rows = list(_db.session.execute(_db.select(Vehicle)).scalars())
    assert rows == [] or rows[0].foto_path is None


def test_image_upload_rejects_oversize(client, db, app):
    user = _create_user()
    _login(client, user.email)
    # 6 MB blob; well above the 5 MB cap.
    payload = b"\x00" * (6 * 1024 * 1024)
    data = {
        "marca": "Honda", "modelo": "Civic", "anio": "2019",
        "foto": (io.BytesIO(payload), "big.jpg", "image/jpeg"),
    }
    res = client.post("/vehicles/new", data=data, content_type="multipart/form-data", follow_redirects=False)
    # MAX_CONTENT_LENGTH or FileSize validator triggers — either way, no row created.
    assert res.status_code in (200, 400, 413)
    rows = list(_db.session.execute(_db.select(Vehicle)).scalars())
    assert rows == []
