"""Seed loader for the GIULIANO PMV (Lote 10).

Drives the ``flask seed [--reset] [--demo]`` CLI. Idempotent: every entity has
a natural key (email for users, slug for workshops/stores, codigo_oem for
parts), so re-running the same seed simply UPDATES known rows.

Inputs:
    seeds/users.json       — admin + 5 usuarios (with vehicles)
    seeds/workshops.json   — 20 talleres + 10-service catalog
    seeds/parts.json       — 1 default tienda + 50 parts

Outputs (return value of ``run_seed``):
    dict[str, int] — counts per entity created or upserted, for human echo.

Demo mode (``--demo``) additionally builds:
    - 5 QuoteRequests across 3 random usuarios, each with 3 talleres targeted.
    - 2-3 quote responses per request (varying price + tiempo).
    - One winner is selected on one of them (Order status creada).
    - One Order is force-marked as ``pagada`` + ``service_status=finalizado``
      so admin metrics + the tracking page show realistic state.
"""
from __future__ import annotations

import json
import random
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, Iterable

from passlib.hash import bcrypt
from sqlalchemy import func

from app.extensions import db
from app.models import (
    ApprovalStatus,
    Combustible,
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    OrderStatusHistory,
    Part,
    QRStatus,
    Quote,
    QuoteRequest,
    QuoteRequestTarget,
    QuoteStatus,
    Role,
    Service,
    ServiceStatus,
    Store,
    StoreProfile,
    Transaction,
    Transmision,
    Urgencia,
    User,
    UserStatus,
    Vehicle,
    Workshop,
    WorkshopProfile,
    workshop_services,
)


SEEDS_DIR = Path(__file__).resolve().parent.parent / "seeds"


# ---------------------------------------------------------------------------
# Bcrypt — cheap rounds for seed throughput; production code uses 12.
# ---------------------------------------------------------------------------

def _hash(password: str) -> str:
    return bcrypt.using(rounds=4).hash(password)


def _now() -> datetime:
    return datetime.now(timezone.utc)


# ---------------------------------------------------------------------------
# JSON load helpers
# ---------------------------------------------------------------------------

def _load(name: str) -> Dict[str, Any]:
    path = SEEDS_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"Falta el archivo seed: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# Reset path — drop & recreate every table; safe ONLY when explicitly opted in.
# ---------------------------------------------------------------------------

def _reset_database() -> None:
    """Drop & recreate every metadata-known table.

    Note: we do NOT touch alembic_version, so Flask-Migrate keeps believing the
    DB is at HEAD. The intent is to wipe data for a clean reseed.
    """
    db.session.commit()
    db.drop_all()
    db.create_all()


# ---------------------------------------------------------------------------
# Upsert helpers
# ---------------------------------------------------------------------------

def _upsert_user(*, email: str, password: str, role: Role, status: UserStatus,
                 email_verified: bool = True) -> tuple[User, bool]:
    email_norm = email.strip().lower()
    user = db.session.execute(
        db.select(User).where(func.lower(User.email) == email_norm)
    ).scalar_one_or_none()
    created = False
    if user is None:
        user = User(
            email=email_norm,
            password_hash=_hash(password),
            role=role,
            status=status,
            email_verified=email_verified,
        )
        db.session.add(user)
        db.session.flush()
        created = True
    else:
        # Refresh role/status/password to match the seed (idempotent reset).
        user.role = role
        user.status = status
        user.email_verified = email_verified
        # Don't rotate password on every seed — keeps demo creds stable.
    return user, created


def _upsert_workshop_profile(user: User) -> WorkshopProfile:
    profile = db.session.execute(
        db.select(WorkshopProfile).where(WorkshopProfile.user_id == user.id)
    ).scalar_one_or_none()
    if profile is None:
        profile = WorkshopProfile(
            user_id=user.id,
            approval_status=ApprovalStatus.APPROVED,
            approved_at=_now(),
        )
        db.session.add(profile)
        db.session.flush()
    else:
        profile.approval_status = ApprovalStatus.APPROVED
        profile.approved_at = profile.approved_at or _now()
    return profile


def _upsert_store_profile(user: User) -> StoreProfile:
    profile = db.session.execute(
        db.select(StoreProfile).where(StoreProfile.user_id == user.id)
    ).scalar_one_or_none()
    if profile is None:
        profile = StoreProfile(
            user_id=user.id,
            approval_status=ApprovalStatus.APPROVED,
            approved_at=_now(),
        )
        db.session.add(profile)
        db.session.flush()
    else:
        profile.approval_status = ApprovalStatus.APPROVED
        profile.approved_at = profile.approved_at or _now()
    return profile


def _coerce_combustible(raw) -> Combustible | None:
    if not raw:
        return None
    try:
        return Combustible(str(raw).strip().lower())
    except ValueError:
        return None


def _coerce_transmision(raw) -> Transmision | None:
    if not raw:
        return None
    try:
        return Transmision(str(raw).strip().lower())
    except ValueError:
        return None


def _ensure_vehicle(owner_id: int, data: dict) -> Vehicle:
    """Idempotent by (owner_id, patente) when patente is present, else by (owner, marca, modelo, anio)."""
    patente = (data.get("patente") or "").strip().upper() or None
    q = db.select(Vehicle).where(Vehicle.owner_id == owner_id)
    if patente:
        q = q.where(Vehicle.patente == patente)
    else:
        q = q.where(
            Vehicle.marca == data["marca"],
            Vehicle.modelo == data["modelo"],
            Vehicle.anio == int(data["anio"]),
        )
    veh = db.session.execute(q).scalar_one_or_none()
    if veh is None:
        veh = Vehicle(
            owner_id=owner_id,
            marca=data["marca"],
            modelo=data["modelo"],
            anio=int(data["anio"]),
            kilometraje=data.get("kilometraje"),
            patente=patente,
            color=data.get("color"),
            combustible=_coerce_combustible(data.get("combustible")),
            transmision=_coerce_transmision(data.get("transmision")),
        )
        db.session.add(veh)
        db.session.flush()
    return veh


# ---------------------------------------------------------------------------
# Seed users + vehicles
# ---------------------------------------------------------------------------

def _seed_users() -> dict:
    data = _load("users.json")
    counts = {"admin": 0, "usuarios": 0, "vehicles": 0}

    admin_data = data["admin"]
    admin, created = _upsert_user(
        email=admin_data["email"],
        password=admin_data["password"],
        role=Role.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
    )
    counts["admin"] = 1 if created else 0

    for u in data.get("usuarios", []):
        user, created = _upsert_user(
            email=u["email"],
            password=u["password"],
            role=Role.USUARIO,
            status=UserStatus.ACTIVE,
            email_verified=u.get("email_verified", True),
        )
        if created:
            counts["usuarios"] += 1
        for v in u.get("vehicles", []):
            _ensure_vehicle(user.id, v)
            counts["vehicles"] += 1

    db.session.commit()
    return counts


# ---------------------------------------------------------------------------
# Seed services + workshops
# ---------------------------------------------------------------------------

def _seed_services(catalog: list[dict]) -> int:
    count = 0
    for s in catalog:
        existing = db.session.execute(
            db.select(Service).where(Service.codigo == s["codigo"])
        ).scalar_one_or_none()
        if existing is None:
            db.session.add(Service(codigo=s["codigo"], nombre=s["nombre"]))
            count += 1
        else:
            existing.nombre = s["nombre"]
    db.session.flush()
    return count


def _attach_workshop_services(workshop: Workshop, codes: list[str]) -> None:
    if not codes:
        return
    services = list(
        db.session.execute(
            db.select(Service).where(Service.codigo.in_(codes))
        ).scalars()
    )
    # Re-link M2M deterministically.
    db.session.execute(
        workshop_services.delete().where(workshop_services.c.workshop_id == workshop.id)
    )
    for svc in services:
        db.session.execute(
            workshop_services.insert().values(
                workshop_id=workshop.id, service_id=svc.id
            )
        )


def _seed_workshops() -> dict:
    data = _load("workshops.json")
    counts = {"services": _seed_services(data.get("service_catalog", [])), "talleres": 0}

    for t in data.get("talleres", []):
        owner_email = t["owner_email"]
        # The workshop owner becomes a TALLER user, ACTIVE + approved.
        user, _ = _upsert_user(
            email=owner_email,
            password="taller",  # demo password; documented in README
            role=Role.TALLER,
            status=UserStatus.ACTIVE,
            email_verified=True,
        )
        _upsert_workshop_profile(user)

        slug = t["slug"]
        ws = db.session.execute(
            db.select(Workshop).where(Workshop.slug == slug)
        ).scalar_one_or_none()
        if ws is None:
            ws = Workshop(
                user_id=user.id,
                slug=slug,
                nombre=t["nombre"],
                direccion=t["direccion"],
                ciudad=t["ciudad"],
                barrio=t.get("barrio"),
                lat=Decimal(str(t["lat"])),
                lng=Decimal(str(t["lng"])),
                telefono=t.get("telefono"),
                email=t.get("email"),
                descripcion=t.get("descripcion"),
                rating_avg=Decimal(str(t.get("rating_avg", 0))),
                rating_count=int(t.get("rating_count", 0)),
                approved=True,
            )
            db.session.add(ws)
            db.session.flush()
            counts["talleres"] += 1
        else:
            ws.user_id = user.id
            ws.nombre = t["nombre"]
            ws.direccion = t["direccion"]
            ws.ciudad = t["ciudad"]
            ws.barrio = t.get("barrio")
            ws.lat = Decimal(str(t["lat"]))
            ws.lng = Decimal(str(t["lng"]))
            ws.telefono = t.get("telefono")
            ws.email = t.get("email")
            ws.descripcion = t.get("descripcion")
            ws.rating_avg = Decimal(str(t.get("rating_avg", 0)))
            ws.rating_count = int(t.get("rating_count", 0))
            ws.approved = True

        _attach_workshop_services(ws, t.get("services", []))

    db.session.commit()
    return counts


# ---------------------------------------------------------------------------
# Seed default tienda + parts
# ---------------------------------------------------------------------------

def _seed_parts() -> dict:
    data = _load("parts.json")
    tienda_data = data["tienda_default"]
    counts = {"tienda": 0, "parts": 0}

    user, created = _upsert_user(
        email=tienda_data["owner_email"],
        password=tienda_data["owner_password"],
        role=Role.TIENDA,
        status=UserStatus.ACTIVE,
        email_verified=True,
    )
    _upsert_store_profile(user)

    slug = tienda_data["slug"]
    store = db.session.execute(
        db.select(Store).where(Store.slug == slug)
    ).scalar_one_or_none()
    if store is None:
        store = Store(
            user_id=user.id,
            slug=slug,
            nombre=tienda_data["nombre"],
            direccion=tienda_data["direccion"],
            ciudad=tienda_data["ciudad"],
            lat=Decimal(str(tienda_data["lat"])),
            lng=Decimal(str(tienda_data["lng"])),
            telefono=tienda_data.get("telefono"),
            email=tienda_data.get("email"),
            descripcion=tienda_data.get("descripcion"),
            approved=True,
        )
        db.session.add(store)
        db.session.flush()
        counts["tienda"] = 1
    else:
        store.user_id = user.id
        store.nombre = tienda_data["nombre"]
        store.direccion = tienda_data["direccion"]
        store.ciudad = tienda_data["ciudad"]
        store.lat = Decimal(str(tienda_data["lat"]))
        store.lng = Decimal(str(tienda_data["lng"]))
        store.telefono = tienda_data.get("telefono")
        store.email = tienda_data.get("email")
        store.descripcion = tienda_data.get("descripcion")
        store.approved = True

    for p in data.get("parts", []):
        codigo = p.get("codigo_oem")
        existing = None
        if codigo:
            existing = db.session.execute(
                db.select(Part).where(
                    Part.store_id == store.id, Part.codigo_oem == codigo
                )
            ).scalar_one_or_none()
        if existing is None:
            part = Part(
                store_id=store.id,
                nombre=p["nombre"],
                marca=p.get("marca"),
                modelo_compatible=p.get("modelo_compatible"),
                sku=codigo,  # use codigo_oem as sku for FTS coverage
                codigo_oem=codigo,
                anio_compat_min=p.get("anio_compat_min"),
                anio_compat_max=p.get("anio_compat_max"),
                precio=Decimal(str(p["precio"])),
                stock=int(p.get("stock", 0)),
                dias_entrega=int(p.get("dias_entrega", 3)),
                descripcion=p.get("descripcion"),
                active=True,
            )
            db.session.add(part)
            counts["parts"] += 1
        else:
            existing.nombre = p["nombre"]
            existing.marca = p.get("marca")
            existing.modelo_compatible = p.get("modelo_compatible")
            existing.anio_compat_min = p.get("anio_compat_min")
            existing.anio_compat_max = p.get("anio_compat_max")
            existing.precio = Decimal(str(p["precio"]))
            existing.stock = int(p.get("stock", 0))
            existing.dias_entrega = int(p.get("dias_entrega", 3))
            existing.descripcion = p.get("descripcion")
            existing.active = True

    db.session.commit()
    return counts


# ---------------------------------------------------------------------------
# Demo mode — sample quotes + orders for the investor demo state.
# ---------------------------------------------------------------------------

DEMO_DESCRIPTIONS = [
    "Necesito cambiar las pastillas de freno delanteras y revisar el ruido al frenar.",
    "Cambio de aceite + filtro y revisión general de mantenimiento (15.000 km).",
    "Tengo una vibración al alinear, creo que necesito alineación + balanceo.",
    "Revisar la batería, me ha costado encender el auto las últimas mañanas.",
    "Servicio de afinamiento completo y cambio de bujías por kilometraje.",
]


def _seed_demo() -> dict:
    """Build a vivid demo state: 5 quote requests, multi-taller responses, 1 paid+finalized order."""
    counts = {"requests": 0, "responses": 0, "orders": 0}

    # Skip if already seeded with demo data — natural key: 5 most recent QRs by these usuarios.
    existing = db.session.execute(
        db.select(func.count()).select_from(QuoteRequest)
    ).scalar_one() or 0
    if existing >= 5:
        # Already richly populated. No-op.
        return counts

    usuarios = list(
        db.session.execute(
            db.select(User).where(User.role == Role.USUARIO).order_by(User.id)
        ).scalars()
    )
    talleres = list(
        db.session.execute(
            db.select(Workshop).where(Workshop.approved == True).order_by(Workshop.id)  # noqa: E712
        ).scalars()
    )
    if len(usuarios) < 3 or len(talleres) < 4:
        return counts

    rnd = random.Random(42)  # deterministic demo
    now = _now()

    for i in range(5):
        usuario = usuarios[i % len(usuarios)]
        vehiculo = db.session.execute(
            db.select(Vehicle)
            .where(Vehicle.owner_id == usuario.id)
            .order_by(Vehicle.id)
            .limit(1)
        ).scalar_one_or_none()
        if vehiculo is None:
            continue

        targets = rnd.sample(talleres, k=3)
        qr = QuoteRequest(
            user_id=usuario.id,
            vehicle_id=vehiculo.id,
            descripcion=DEMO_DESCRIPTIONS[i],
            urgencia=Urgencia.MEDIA,
            status=QRStatus.ABIERTA,
            expires_at=now + timedelta(days=7),
        )
        db.session.add(qr)
        db.session.flush()
        counts["requests"] += 1

        for t in targets:
            db.session.add(
                QuoteRequestTarget(request_id=qr.id, workshop_id=t.id, notified_at=now)
            )

        # 2-3 talleres respond with varied prices.
        responders = targets[: rnd.choice([2, 3])]
        base_price = rnd.choice([320, 480, 760, 980, 1450])
        for j, t in enumerate(responders):
            price = Decimal(str(base_price + rnd.randint(-80, 200)))
            db.session.add(
                Quote(
                    request_id=qr.id,
                    workshop_id=t.id,
                    precio_estimado=price,
                    descripcion_trabajo="Diagnóstico inicial + trabajo descrito. Garantía 30 días.",
                    tiempo_estimado_dias=rnd.choice([1, 2, 3]),
                    repuestos_sugeridos=[],
                    status=QuoteStatus.ENVIADA,
                    validity_until=qr.expires_at,
                )
            )
            counts["responses"] += 1

    db.session.commit()

    # Pick the FIRST QR and seleccionar el ganador para crear una Order pagada finalizada.
    first_qr = db.session.execute(
        db.select(QuoteRequest).order_by(QuoteRequest.id.asc()).limit(1)
    ).scalar_one_or_none()
    if first_qr is None:
        return counts

    quotes = list(
        db.session.execute(
            db.select(Quote)
            .where(Quote.request_id == first_qr.id, Quote.status == QuoteStatus.ENVIADA)
            .order_by(Quote.precio_estimado.asc())
        ).scalars()
    )
    if not quotes:
        return counts

    winner = quotes[0]

    # Atomic-ish: mark winner SELECCIONADA, siblings RECHAZADA, QR CERRADA.
    winner.status = QuoteStatus.SELECCIONADA
    for q in quotes[1:]:
        q.status = QuoteStatus.RECHAZADA
    first_qr.status = QRStatus.CERRADA
    first_qr.closed_at = now

    # Build the Order — service item + commission.
    workshop = db.session.get(Workshop, winner.workshop_id)
    commission_pct = Decimal("0.07")
    subtotal = winner.precio_estimado
    comision = (subtotal * commission_pct).quantize(Decimal("0.01"))
    order = Order(
        user_id=first_qr.user_id,
        quote_id=winner.id,
        workshop_id=workshop.id if workshop else None,
        total=subtotal,
        comision=comision,
        status=OrderStatus.PAGADA,
        service_status=ServiceStatus.FINALIZADO,
        paid_at=now,
        mp_payment_id=f"DEMO-PAID-{first_qr.id}",
    )
    db.session.add(order)
    db.session.flush()

    db.session.add(
        OrderItem(
            order_id=order.id,
            type=ItemType.SERVICE,
            ref_id=winner.id,
            descripcion=f"Servicio: {winner.descripcion_trabajo[:80]}",
            qty=1,
            precio_unit=subtotal,
            subtotal=subtotal,
        )
    )

    db.session.add(
        Transaction(
            order_id=order.id,
            mp_payment_id=order.mp_payment_id,
            monto=subtotal,
            status="approved",
            raw_payload={"simulated": True, "demo": True, "comision": str(comision)},
        )
    )

    # Tracking history: pendiente -> en_proceso -> finalizado
    for st, delta_min in [
        (ServiceStatus.PENDIENTE, 0),
        (ServiceStatus.EN_PROCESO, 60),
        (ServiceStatus.FINALIZADO, 240),
    ]:
        db.session.add(
            OrderStatusHistory(
                order_id=order.id,
                status=st,
                by_user_id=first_qr.user_id,
                notes=None,
            )
        )
    counts["orders"] = 1

    db.session.commit()
    return counts


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------

def run_seed(*, reset: bool = False, demo: bool = False) -> Dict[str, int]:
    """Top-level entry point used by ``flask seed``.

    Returns a mapping of entity -> created/upsert count for human echo.
    """
    if reset:
        _reset_database()

    totals: Dict[str, int] = {}
    user_counts = _seed_users()
    totals.update({f"user.{k}": v for k, v in user_counts.items()})

    workshop_counts = _seed_workshops()
    totals.update({f"workshop.{k}": v for k, v in workshop_counts.items()})

    parts_counts = _seed_parts()
    totals.update({f"part.{k}": v for k, v in parts_counts.items()})

    if demo:
        demo_counts = _seed_demo()
        totals.update({f"demo.{k}": v for k, v in demo_counts.items()})

    return totals
