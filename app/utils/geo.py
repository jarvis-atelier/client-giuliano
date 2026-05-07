"""Geo helpers — Haversine, bounding box, Nominatim client w/ cache + backoff.

Pure-math helpers (`haversine_km`, `bounding_box`) have no Flask dependency.
The Nominatim client (`geocode_address`, `reverse_geocode`) DOES need
``current_app`` for the User-Agent and DB session.
"""
from __future__ import annotations

import hashlib
import math
import threading
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional, Tuple

import requests
from flask import current_app

from app.extensions import db
from app.models import GeocodeCache

NOMINATIM_BASE = "https://nominatim.openstreetmap.org"
NOMINATIM_TIMEOUT = 10
NOMINATIM_MIN_INTERVAL = 1.0  # seconds — Nominatim usage policy
NOMINATIM_RETRIES = 3
GEOCODE_CACHE_TTL_DAYS = 90

# Module-level throttle lock — single-process apps only. Acceptable for PMV.
_THROTTLE_LOCK = threading.Lock()
_LAST_CALL_TS: float = 0.0


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in kilometres between two WGS-84 points."""
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def bounding_box(
    lat: float, lng: float, radius_km: float
) -> Tuple[float, float, float, float]:
    """Return (lat_min, lat_max, lng_min, lng_max) for a SQL pre-filter.

    The result is conservative (a square in degrees, not a true circle) so any
    candidate falling outside is guaranteed to be > radius_km away.
    """
    lat_delta = radius_km / 111.0
    lng_delta = radius_km / (111.0 * max(math.cos(math.radians(lat)), 0.01))
    return (lat - lat_delta, lat + lat_delta, lng - lng_delta, lng + lng_delta)


def _normalize(query: str) -> str:
    return " ".join((query or "").strip().lower().split())


def _hash(query: str) -> str:
    return hashlib.sha256(_normalize(query).encode("utf-8")).hexdigest()


def _throttle() -> None:
    """Block until at least NOMINATIM_MIN_INTERVAL has elapsed since the last call."""
    global _LAST_CALL_TS
    with _THROTTLE_LOCK:
        now = time.monotonic()
        wait = NOMINATIM_MIN_INTERVAL - (now - _LAST_CALL_TS)
        if wait > 0:
            time.sleep(wait)
        _LAST_CALL_TS = time.monotonic()


def _user_agent() -> str:
    return current_app.config.get(
        "NOMINATIM_USER_AGENT", "autobit-pmv/0.1 (contact@example.com)"
    )


def _cache_get(query: str) -> Optional[Tuple[float, float]]:
    h = _hash(query)
    row = db.session.execute(
        db.select(GeocodeCache).where(GeocodeCache.query_hash == h)
    ).scalar_one_or_none()
    if not row:
        return None
    expires = row.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires < datetime.now(timezone.utc):
        return None
    return float(row.lat), float(row.lng)


def _cache_set(query: str, lat: float, lng: float) -> None:
    h = _hash(query)
    expires_at = datetime.now(timezone.utc) + timedelta(days=GEOCODE_CACHE_TTL_DAYS)
    existing = db.session.execute(
        db.select(GeocodeCache).where(GeocodeCache.query_hash == h)
    ).scalar_one_or_none()
    if existing:
        existing.lat = Decimal(str(lat))
        existing.lng = Decimal(str(lng))
        existing.expires_at = expires_at
        existing.query_text = query[:500]
    else:
        db.session.add(
            GeocodeCache(
                query_hash=h,
                query_text=query[:500],
                lat=Decimal(str(lat)),
                lng=Decimal(str(lng)),
                expires_at=expires_at,
            )
        )
    db.session.commit()


def _request_nominatim(path: str, params: dict) -> Optional[dict]:
    """Call Nominatim with throttle + retry on 429/5xx. Returns JSON or None."""
    headers = {"User-Agent": _user_agent(), "Accept-Language": "es"}
    backoff = 1.0
    for attempt in range(NOMINATIM_RETRIES):
        _throttle()
        try:
            r = requests.get(
                f"{NOMINATIM_BASE}{path}",
                params=params,
                headers=headers,
                timeout=NOMINATIM_TIMEOUT,
            )
        except requests.RequestException as e:
            current_app.logger.warning("nominatim network error: %s", e)
            time.sleep(backoff)
            backoff *= 2
            continue

        if r.status_code == 200:
            try:
                return r.json()
            except ValueError:
                return None
        if r.status_code in (429, 503):
            time.sleep(backoff)
            backoff *= 2
            continue
        # 4xx (other) — give up
        current_app.logger.warning("nominatim %s: %s", r.status_code, r.text[:200])
        return None
    return None


def geocode_address(address: str) -> Optional[Tuple[float, float]]:
    """Geocode an address. Cache hits avoid a Nominatim round-trip."""
    address = (address or "").strip()
    if len(address) < 3:
        return None

    cached = _cache_get(address)
    if cached is not None:
        return cached

    payload = _request_nominatim(
        "/search",
        {
            "q": address,
            "format": "json",
            "limit": 1,
            "addressdetails": 0,
            # Perú locale (PMV es-PE). Other AR/UY/CL fallbacks dropped.
            "countrycodes": "pe",
        },
    )
    if not payload or not isinstance(payload, list) or not payload:
        return None

    try:
        lat = float(payload[0]["lat"])
        lng = float(payload[0]["lon"])
    except (KeyError, TypeError, ValueError):
        return None

    _cache_set(address, lat, lng)
    return lat, lng


def reverse_geocode(lat: float, lng: float) -> Optional[dict]:
    """Reverse a (lat, lng) → human-readable address dict, or None."""
    payload = _request_nominatim(
        "/reverse",
        {"lat": str(lat), "lon": str(lng), "format": "json"},
    )
    if not payload or not isinstance(payload, dict):
        return None
    return {
        "display_name": payload.get("display_name"),
        "address": payload.get("address", {}),
    }
