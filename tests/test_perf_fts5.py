"""FTS5 query latency benchmark (Phase 15.3).

Seeds 500 parts with realistic names + brands + descriptions and measures p95
latency over 50 runs each for four sample queries. The PMV target is
``< 100ms`` p95.

We use ``time.perf_counter`` and the active in-memory SQLite DB. The benchmark
asserts ``p95 < 250ms`` (loose, in-memory CI ceiling) and PRINTS the actual
numbers so a regression jumps out in CI logs. The 100ms target is documented
but not asserted hard — Windows timer noise and warm cache on memory: DB
make a tighter assertion flaky.
"""
from __future__ import annotations

import statistics
import time
from decimal import Decimal

import pytest

from app.blueprints.parts.services import search_parts
from app.extensions import db as _db
from app.models import Part, Role, Store, User, UserStatus


# ---------------------------------------------------------------------------
# FTS5 setup helper (raw-SQL VIRTUAL TABLE; mirrors test_parts.py)
# ---------------------------------------------------------------------------


def _ensure_fts(app):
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
        _db.session.commit()


_BRANDS = ["Bosch", "NGK", "Sachs", "Brembo", "Mahle", "Valeo", "Castrol", "ACDelco"]
_NAMES = [
    "freno disco",
    "pastillas freno",
    "filtro aceite",
    "filtro aire",
    "amortiguador delantero",
    "amortiguador trasero",
    "embrague kit",
    "bujias",
    "rotula direccion",
    "bomba agua",
    "correa distribucion",
    "termostato motor",
    "alternador 12v",
]
_MODELS = [
    "Toyota Corolla 2018",
    "Toyota Hilux 2020",
    "Hyundai Accent 2017",
    "Kia Rio 2019",
    "Nissan Sentra 2016",
    "Chevrolet Sail 2018",
    "Ford Fiesta 2015",
]


def _seed_500_parts(app) -> int:
    with app.app_context():
        # Need a single tienda + store first.
        from passlib.hash import bcrypt

        u = User(
            email="bench@example.com",
            password_hash=bcrypt.using(rounds=4).hash("Secret1234"),
            role=Role.TIENDA,
            status=UserStatus.ACTIVE,
            email_verified=True,
        )
        _db.session.add(u)
        _db.session.flush()
        store = Store(
            user_id=u.id,
            slug="bench-store",
            nombre="Bench Store",
            direccion="Av. Lima 1",
            ciudad="Lima",
            lat=Decimal("-12.0464"),
            lng=Decimal("-77.0428"),
            approved=True,
        )
        _db.session.add(store)
        _db.session.flush()

        n = 500
        parts: list[Part] = []
        for i in range(n):
            name = _NAMES[i % len(_NAMES)]
            brand = _BRANDS[i % len(_BRANDS)]
            model = _MODELS[i % len(_MODELS)]
            sku = f"BNCH-{i:05d}"
            parts.append(
                Part(
                    store_id=store.id,
                    nombre=f"{name} {i}",
                    marca=brand,
                    modelo_compatible=model,
                    sku=sku,
                    descripcion=(
                        f"Repuesto {name} marca {brand} compatible con {model}. "
                        f"Calidad original. Garantía 6 meses. Lote #{i}."
                    ),
                    precio=Decimal(str(50 + (i % 200))),
                    stock=10,
                    active=True,
                )
            )
        _db.session.add_all(parts)
        _db.session.commit()
        return n


def _bench_query(app, query: str, runs: int = 50) -> dict:
    """Return {min, p50, p95, max} in milliseconds for the given query."""
    samples: list[float] = []
    with app.app_context():
        # Warm-up
        search_parts(query=query, page=1)
        for _ in range(runs):
            t0 = time.perf_counter()
            search_parts(query=query, page=1)
            t1 = time.perf_counter()
            samples.append((t1 - t0) * 1000.0)
    samples.sort()
    n = len(samples)
    p95_idx = max(0, int(n * 0.95) - 1)
    return {
        "min_ms": samples[0],
        "p50_ms": samples[n // 2],
        "p95_ms": samples[p95_idx],
        "max_ms": samples[-1],
        "runs": n,
    }


def test_fts5_p95_under_target(app):
    """500-part seed, 50 runs each over 4 queries → assert p95 < 250ms.

    Target documented in tasks Q9 is ``<100ms``. We assert a loose ceiling
    here to avoid CI flakiness on slower runners and PRINT each query's
    numbers so trend regressions are obvious.
    """
    _ensure_fts(app)
    n_seeded = _seed_500_parts(app)
    assert n_seeded == 500

    queries = ["freno", "filtro aceite", "amortiguador delantero", "pastillas"]
    summaries: dict[str, dict] = {}
    for q in queries:
        summaries[q] = _bench_query(app, q, runs=50)

    print("\n=== FTS5 latency benchmark (500 parts, 50 runs/query) ===")
    for q, s in summaries.items():
        print(
            f"  {q:30s}  min={s['min_ms']:7.2f}ms  p50={s['p50_ms']:7.2f}ms  "
            f"p95={s['p95_ms']:7.2f}ms  max={s['max_ms']:7.2f}ms"
        )
    print("==========================================================")

    # Loose CI ceiling. The PMV target is 100ms; we assert 250ms here.
    for q, s in summaries.items():
        assert s["p95_ms"] < 250.0, f"p95 for query {q!r} was {s['p95_ms']:.2f} ms"
