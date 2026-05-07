"""MercadoPago client + webhook signature verification.

NOTE — DORMANT POST-PMV STUB (Lote 10):
    This module ships UNUSED in the PMV. The PMV uses a SIMULATED checkout
    (see ``app/blueprints/checkout/services.py::process_simulated_payment``)
    because the target market is Perú and MP-Argentina is the wrong gateway.

    This file is intentionally kept as a reference implementation for the
    post-PMV reactivation path:

      1. If the post-PMV decision is to integrate MercadoPago for non-Perú
         markets (AR, BR, CL, MX, UY), the public API below is already wired
         and tested via signature fixtures — re-enable it by:
            a. Wiring ``create_preference`` into ``checkout/services.py``.
            b. Adding a ``/checkout/webhook`` route that calls
               ``verify_signature`` and ``get_payment``.
            c. Setting ``MP_ACCESS_TOKEN`` and ``MP_WEBHOOK_SECRET`` env vars.
      2. If the post-PMV decision is to integrate a Perú-native gateway
         (Culqi, Niubiz, Yape, Izipay), use this module as the structural
         template for the new integration: same shape (``create_preference``,
         ``get_payment``, ``verify_signature``), different vendor.

    Coverage of this file is 0% in the test suite — that is intentional, the
    module is dormant. ``MP_ACCESS_TOKEN`` is empty by default; calling
    ``create_preference`` without it raises ``RuntimeError``.

This is the integration layer for Checkout Pro. The flow:

  1. ``create_preference(...)``: server-side preference creation. Returns the MP
     dict including ``init_point`` (sandbox or prod URL based on
     ``MP_ENVIRONMENT``).
  2. ``get_payment(payment_id)``: fetches fresh payment status. Used by the
     webhook (idempotent processing, do not trust webhook payload alone) and by
     the local-dev fallback ``/refresh-payment`` route.
  3. ``verify_signature(headers, body, secret)``: MP-style HMAC-SHA256 over the
     manifest ``id={data.id};request-id={x-request-id};ts={ts};`` per the
     official x-signature contract. Returns True/False (never raises).

Envs read at runtime via ``current_app.config``:

    MP_ACCESS_TOKEN     — bearer token (sandbox or prod)
    MP_WEBHOOK_SECRET   — secret used to validate the x-signature header
    MP_ENVIRONMENT      — sandbox|production (informational; SDK selects URL
                          based on the access token already, but we keep the
                          flag to make signage of init_point explicit)

In tests, monkeypatch ``app.utils.mp.create_preference`` and
``app.utils.mp.get_payment``. ``verify_signature`` is exercised by real HMAC
fixtures in ``tests/test_checkout.py``.
"""
from __future__ import annotations

import hashlib
import hmac
import logging
from typing import Any, Mapping, Optional

from flask import current_app

logger = logging.getLogger(__name__)


# ============================================================================
# SDK access — lazy import + lazy init
# ============================================================================


def _sdk():
    """Return a configured ``mercadopago.SDK`` instance.

    Imported lazily so the module loads without the SDK installed (tests
    monkeypatch ``create_preference`` / ``get_payment`` and never reach this).
    """
    import mercadopago  # type: ignore  # local import — keeps unit tests fast

    token = current_app.config.get("MP_ACCESS_TOKEN") or ""
    if not token:
        raise RuntimeError("MP_ACCESS_TOKEN is not configured.")
    return mercadopago.SDK(token)


# ============================================================================
# Public API
# ============================================================================


def create_preference(
    *,
    order: Any,
    success_url: str,
    failure_url: str,
    pending_url: str,
    notification_url: str,
    external_reference: str,
) -> dict:
    """Create a MercadoPago Checkout Pro preference for ``order``.

    Returns the SDK response payload (a dict including ``id`` and
    ``init_point``). Caller persists ``preference_id`` and redirects the user
    to ``init_point``.
    """
    items = []
    for item in order.items:
        items.append(
            {
                "title": item.descripcion[:240],
                "quantity": int(item.qty),
                "unit_price": float(item.precio_unit),
                "currency_id": "ARS",
            }
        )
    if not items:
        # Fallback single line — MP rejects empty items lists.
        items = [
            {
                "title": f"Orden #{order.id}",
                "quantity": 1,
                "unit_price": float(order.total or 0),
                "currency_id": "ARS",
            }
        ]

    payload = {
        "items": items,
        "external_reference": str(external_reference),
        "back_urls": {
            "success": success_url,
            "failure": failure_url,
            "pending": pending_url,
        },
        "auto_return": "approved",
        "notification_url": notification_url,
        "statement_descriptor": "AUTOBIT",
        "binary_mode": False,
    }

    resp = _sdk().preference().create(payload)
    body = resp.get("response") if isinstance(resp, dict) else None
    if not body or "init_point" not in body:
        raise RuntimeError(f"MercadoPago preference creation failed: {resp!r}")
    return body


def get_payment(payment_id: str) -> dict:
    """Fetch a payment by id. Returns the MP payment object dict."""
    resp = _sdk().payment().get(str(payment_id))
    body = resp.get("response") if isinstance(resp, dict) else None
    if not body:
        raise RuntimeError(f"MercadoPago payment fetch failed: {resp!r}")
    return body


# ============================================================================
# Signature verification (HMAC-SHA256 over MP manifest)
# ============================================================================


def _parse_signature_header(raw: str) -> tuple[Optional[str], Optional[str]]:
    """Parse an ``x-signature`` header into ``(ts, v1)``.

    The MP header looks like ``ts=1700000000,v1=abcdef...`` (in any order,
    comma-separated key=value). Returns (None, None) when malformed.
    """
    if not raw:
        return None, None
    ts: Optional[str] = None
    v1: Optional[str] = None
    for chunk in raw.split(","):
        chunk = chunk.strip()
        if "=" not in chunk:
            continue
        key, _, val = chunk.partition("=")
        key = key.strip().lower()
        val = val.strip()
        if key == "ts":
            ts = val
        elif key == "v1":
            v1 = val
    return ts, v1


def verify_signature(
    headers: Mapping[str, str],
    body: bytes,
    secret: Optional[str],
    *,
    data_id: Optional[str] = None,
) -> bool:
    """Verify the MercadoPago ``x-signature`` HMAC.

    Per MP webhook docs the manifest is::

        id={data.id};request-id={x-request-id};ts={ts};

    Computed HMAC-SHA256 with the webhook secret. Compared in constant time
    against the ``v1`` segment of the ``x-signature`` header.

    Returns True only on a positive match. Returns False for any of:
      - ``secret`` empty / None
      - missing or malformed ``x-signature`` header
      - missing ``data_id`` AND no body to derive it from
      - HMAC mismatch
    """
    if not secret:
        return False

    sig_header = headers.get("x-signature") or headers.get("X-Signature") or ""
    request_id = headers.get("x-request-id") or headers.get("X-Request-Id") or ""

    ts, v1 = _parse_signature_header(sig_header)
    if not ts or not v1:
        return False

    # Resolve data.id either from the explicit kwarg, or by parsing the body.
    if not data_id:
        try:
            import json as _json

            parsed = _json.loads(body.decode("utf-8")) if body else {}
            data_id = (
                str((parsed.get("data") or {}).get("id"))
                if isinstance(parsed, dict)
                else None
            )
        except Exception:  # pragma: no cover — defensive
            data_id = None

    if not data_id:
        return False

    manifest = f"id:{data_id};request-id:{request_id};ts:{ts};"
    computed = hmac.new(
        secret.encode("utf-8"),
        manifest.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(computed, v1)


# ============================================================================
# Helpers (sandbox flag-aware init_point selection — informational)
# ============================================================================


def is_sandbox() -> bool:
    env = (current_app.config.get("MP_ENVIRONMENT") or "sandbox").strip().lower()
    return env != "production"
