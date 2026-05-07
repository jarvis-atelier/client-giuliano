"""Checkout services — SIMULATED payment for Perú PMV.

This is the simplified Lote 6: no real gateway. The user clicks "Pagar" on
the review page and ``process_simulated_payment`` runs an atomic transaction
that:

  1. Re-fetches the Order, validates ownership + status ``creada``.
  2. Decrements ``Part.stock`` by qty for each part-type OrderItem.
  3. Marks every ACTIVE ``StockReservation`` for that order as ``consumed``.
  4. Creates a Transaction with ``mp_payment_id="SIMULATED-{uuid4}"`` and
     ``mp_status="approved"`` (we keep the ``mp_*`` column names so the real
     gateway can reuse the schema later — Culqi/Yape/Niubiz will populate them
     too).
  5. Computes the platform commission as ``order.total * COMMISSION_PCT``.
  6. Sets ``Order.status = pagada`` and ``Order.paid_at = now()``.

Any exception inside the SAVEPOINT rolls the whole batch back; the route
flashes an error and re-renders the review page. The Order remains ``creada``,
no Transaction was recorded, no stock was decremented, and reservations stay
active.

The MP_*-named columns on ``Order``/``Transaction`` are preserved verbatim so
the real Perú gateway integration (post-PMV) can map onto the same fields.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from flask import current_app
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import (
    ItemType,
    Order,
    OrderItem,
    OrderStatus,
    Part,
    ReservationStatus,
    StockReservation,
    Transaction,
    User,
)
from app.services import notifications as notif
from app.utils.audit import audit


class CheckoutServiceError(Exception):
    """Domain error raised by checkout services. Routes flash + redirect."""

    def __init__(self, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def get_order_for_owner_or_404(*, user_id: int, order_id: int) -> Order:
    """Return the Order if it belongs to the user, else abort 404."""
    from flask import abort

    order = db.session.get(Order, int(order_id))
    if order is None or order.user_id != user_id:
        abort(404)
    return order


def process_simulated_payment(*, order_id: int, usuario: User) -> Order:
    """Atomically transition an Order from ``creada`` to ``pagada`` (PMV mock).

    All side effects (stock decrement, reservation consume, transaction record,
    order flip, audit log) live inside a single SAVEPOINT. On any DB failure
    we rollback and raise ``CheckoutServiceError`` so the caller can re-render
    the review page with a flashed error.
    """
    order = db.session.get(Order, int(order_id))
    if order is None or order.user_id != usuario.id:
        raise CheckoutServiceError("Pedido no encontrado.", status_code=404)

    if order.status != OrderStatus.CREADA:
        raise CheckoutServiceError(
            "Este pedido ya fue procesado.", status_code=409
        )

    commission_pct = Decimal(str(current_app.config.get("COMMISSION_PCT", "0.07")))
    now = _utcnow()
    payment_token = f"SIMULATED-{uuid.uuid4().hex}"

    try:
        with db.session.begin_nested():
            # 1) Decrement Part.stock for each part item; 2) consume reservations.
            for item in list(order.items):
                if item.type != ItemType.PART:
                    continue
                part = db.session.get(Part, int(item.ref_id))
                if part is None:
                    raise CheckoutServiceError(
                        "Repuesto no disponible.", status_code=409
                    )
                if part.stock < int(item.qty):
                    raise CheckoutServiceError(
                        f"Sin stock suficiente para {part.nombre}.",
                        status_code=409,
                    )
                part.stock = int(part.stock) - int(item.qty)

            reservations = list(
                db.session.execute(
                    db.select(StockReservation).where(
                        StockReservation.order_id == order.id,
                        StockReservation.status == ReservationStatus.ACTIVE,
                    )
                ).scalars()
            )
            for r in reservations:
                r.status = ReservationStatus.CONSUMED

            # 3) Persist the simulated transaction.
            tx = Transaction(
                order_id=order.id,
                mp_payment_id=payment_token,
                monto=Decimal(str(order.total or 0)),
                status="approved",
                raw_payload={
                    "simulated": True,
                    "ts": now.isoformat(),
                    "note": "PMV — simulated payment, no real gateway charged.",
                },
            )
            db.session.add(tx)

            # 4) Order transitions to pagada with commission + paid_at.
            order.status = OrderStatus.PAGADA
            order.paid_at = now
            order.mp_payment_id = payment_token
            order.comision = (Decimal(str(order.total or 0)) * commission_pct).quantize(
                Decimal("0.01")
            )

        db.session.commit()
    except CheckoutServiceError:
        db.session.rollback()
        raise
    except SQLAlchemyError as e:
        db.session.rollback()
        raise CheckoutServiceError(
            "No pudimos completar el pago. Intentalo de nuevo.",
            status_code=500,
        ) from e

    audit(
        "payment_simulated",
        actor_id=usuario.id,
        target_id=order.id,
        amount=str(order.total),
        commission=str(order.comision),
        mp_payment_id=payment_token,
    )

    # Lote 7 hooks: spin up tracking + send the receipt email.
    try:
        from app.blueprints.tracking.services import create_job_for_paid_order

        create_job_for_paid_order(order, actor_user_id=usuario.id)
    except Exception:
        pass

    try:
        notif.notify_payment_receipt(order, usuario)
    except Exception:
        pass

    return order


def get_simulated_transaction(order: Order) -> Optional[Transaction]:
    """Return the most recent SIMULATED-* Transaction for the given order, if any."""
    return db.session.execute(
        db.select(Transaction)
        .where(
            Transaction.order_id == order.id,
            Transaction.mp_payment_id.like("SIMULATED-%"),
        )
        .order_by(Transaction.created_at.desc())
    ).scalars().first()
