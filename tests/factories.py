"""factory_boy factories for the GIULIANO PMV test suite (Lote 9).

These exist to remove the boilerplate from tests that just need *some* data:
a logged-in usuario, a couple of approved talleres with a vehicle and an open
QR. Existing tests use bespoke ``_make_*`` helpers; new integration tests
should prefer these factories.

Note: each factory's ``_meta.sqlalchemy_session_persistence = 'commit'`` so
post-build the row is in the DB (no extra ``db.session.commit()`` needed).
The session is bound at fixture time via :func:`bind_session`.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import factory
from factory.alchemy import SQLAlchemyModelFactory
from passlib.hash import bcrypt

from app.extensions import db
from app.models import (
    ApprovalStatus,
    Order,
    OrderStatus,
    Part,
    QRStatus,
    Quote,
    QuoteRequest,
    QuoteStatus,
    Role,
    Store,
    StoreProfile,
    Urgencia,
    User,
    UserStatus,
    Vehicle,
    Workshop,
    WorkshopProfile,
)


def bind_session(session) -> None:
    """Re-bind every factory below to ``session``.

    Called by the ``factories`` pytest fixture once per app context. The
    `_meta` attribute on each subclass shares the metaclass-level container so
    re-assigning ``sqlalchemy_session`` on each is enough.
    """
    for cls in (
        UserFactory,
        WorkshopProfileFactory,
        StoreProfileFactory,
        VehicleFactory,
        WorkshopFactory,
        StoreFactory,
        PartFactory,
        QuoteRequestFactory,
        QuoteFactory,
        OrderFactory,
    ):
        cls._meta.sqlalchemy_session = session
        cls._meta.sqlalchemy_session_persistence = "commit"


# Cheap bcrypt for tests — production code uses rounds=12.
_TEST_PASSWORD = "Secret1234"
_TEST_HASH = bcrypt.using(rounds=4).hash(_TEST_PASSWORD)


class UserFactory(SQLAlchemyModelFactory):
    class Meta:
        model = User
        sqlalchemy_session_persistence = "commit"

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    password_hash = _TEST_HASH
    role = Role.USUARIO
    status = UserStatus.ACTIVE
    email_verified = True
    email_opted_out = False


class WorkshopProfileFactory(SQLAlchemyModelFactory):
    class Meta:
        model = WorkshopProfile
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(
        lambda: UserFactory(role=Role.TALLER, status=UserStatus.ACTIVE).id
    )
    approval_status = ApprovalStatus.APPROVED


class StoreProfileFactory(SQLAlchemyModelFactory):
    class Meta:
        model = StoreProfile
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(
        lambda: UserFactory(role=Role.TIENDA, status=UserStatus.ACTIVE).id
    )
    approval_status = ApprovalStatus.APPROVED


def _make_user_id() -> int:
    return UserFactory().id


class VehicleFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Vehicle
        sqlalchemy_session_persistence = "commit"

    owner_id = factory.LazyFunction(_make_user_id)
    marca = "Toyota"
    modelo = factory.Sequence(lambda n: f"Modelo{n}")
    anio = 2020


def _make_taller_user_id() -> int:
    """Build a fresh taller user and return its id (Workshop has no `user` rel)."""
    user = UserFactory(role=Role.TALLER, status=UserStatus.ACTIVE)
    return user.id


def _make_tienda_user_id() -> int:
    user = UserFactory(role=Role.TIENDA, status=UserStatus.ACTIVE)
    return user.id


class WorkshopFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Workshop
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(_make_taller_user_id)
    slug = factory.Sequence(lambda n: f"taller-{n}")
    nombre = factory.Sequence(lambda n: f"Taller {n}")
    direccion = "Av. Lima 123"
    ciudad = "Lima"
    barrio = "Miraflores"
    lat = Decimal("-12.0464")
    lng = Decimal("-77.0428")
    rating_avg = Decimal("4.5")
    rating_count = 12
    approved = True


class StoreFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Store
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(_make_tienda_user_id)
    slug = factory.Sequence(lambda n: f"tienda-{n}")
    nombre = factory.Sequence(lambda n: f"Tienda {n}")
    direccion = "Jr. Repuestos 456"
    ciudad = "Lima"
    lat = Decimal("-12.097")
    lng = Decimal("-77.034")
    approved = True


class PartFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Part
        sqlalchemy_session_persistence = "commit"

    store_id = factory.LazyFunction(lambda: StoreFactory().id)
    nombre = factory.Sequence(lambda n: f"Repuesto {n}")
    marca = "Bosch"
    modelo_compatible = "Toyota Corolla 2018"
    sku = factory.Sequence(lambda n: f"SKU-{n:05d}")
    precio = Decimal("99.90")
    stock = 10
    active = True


def _make_qr_pair() -> tuple[int, int]:
    user = UserFactory()
    vehicle = VehicleFactory(owner_id=user.id)
    return user.id, vehicle.id


class QuoteRequestFactory(SQLAlchemyModelFactory):
    class Meta:
        model = QuoteRequest
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(_make_user_id)
    # vehicle_id resolved via post-generation if not supplied
    vehicle_id = factory.LazyAttribute(
        lambda obj: VehicleFactory(owner_id=obj.user_id).id
    )
    descripcion = "Necesito revisar el motor y cambiar pastillas de freno."
    urgencia = Urgencia.MEDIA
    status = QRStatus.ABIERTA
    expires_at = factory.LazyFunction(
        lambda: datetime.now(timezone.utc) + timedelta(days=7)
    )


class QuoteFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Quote
        sqlalchemy_session_persistence = "commit"

    request_id = factory.LazyFunction(lambda: QuoteRequestFactory().id)
    workshop_id = factory.LazyFunction(lambda: WorkshopFactory().id)
    precio_estimado = Decimal("1500.00")
    descripcion_trabajo = "Cambio de pastillas y revisión general."
    tiempo_estimado_dias = 3
    status = QuoteStatus.ENVIADA


class OrderFactory(SQLAlchemyModelFactory):
    class Meta:
        model = Order
        sqlalchemy_session_persistence = "commit"

    user_id = factory.LazyFunction(_make_user_id)
    total = Decimal("1500.00")
    comision = Decimal("105.00")
    status = OrderStatus.CREADA
