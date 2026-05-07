"""Tracking service — service-job lifecycle (Phase 10).

The "job" is conceptually an Order in ``status=pagada`` whose
``service_status`` walks the state machine ``pendiente -> en_proceso ->
finalizado``. Each transition is appended to ``OrderStatusHistory`` (one
row per event, immutable). Reverse transitions are admin-only and require
a ``reason`` string.

The post-payment hook ``create_job_for_paid_order(order)`` is called from
``process_simulated_payment`` (Lote 6) right after the Order flips to
``pagada``. It is idempotent — calling it twice for the same Order is a
no-op (we check whether an OSH "pendiente" row already exists for this
Order, and only seed one).
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from decimal import Decimal

from app.extensions import db
from app.models import (
    ApprovalStatus,
    Order,
    OrderStatus,
    OrderStatusHistory,
    Review,
    Role,
    ServiceStatus,
    User,
    Workshop,
)
from app.services import notifications as notif
from app.utils.audit import audit


# ---------------------------------------------------------------------------
# Allowed forward transitions
# ---------------------------------------------------------------------------

FORWARD_TRANSITIONS: dict[ServiceStatus, ServiceStatus] = {
    ServiceStatus.PENDIENTE: ServiceStatus.EN_PROCESO,
    ServiceStatus.EN_PROCESO: ServiceStatus.FINALIZADO,
}


class TrackingError(Exception):
    """Domain error raised by tracking services. Routes turn these into flashes."""

    def __init__(self, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _coerce_status(raw) -> ServiceStatus:
    if isinstance(raw, ServiceStatus):
        return raw
    try:
        return ServiceStatus(str(raw))
    except ValueError as e:
        raise TrackingError("Estado inválido.", status_code=400) from e


# ---------------------------------------------------------------------------
# Lifecycle hook (called by checkout services)
# ---------------------------------------------------------------------------


def create_job_for_paid_order(order: Order, *, actor_user_id: Optional[int] = None) -> bool:
    """Seed a ``pendiente`` history event when an Order transitions to pagada.

    Idempotent: returns ``False`` if the order already has any tracking
    history, ``True`` if a new pendiente row was inserted.

    Caller MUST ensure the Order has been committed before invoking this.
    The function commits its own changes.
    """
    if order is None:
        return False
    if order.status != OrderStatus.PAGADA:
        return False

    existing = db.session.execute(
        db.select(db.func.count(OrderStatusHistory.id)).where(
            OrderStatusHistory.order_id == order.id
        )
    ).scalar_one() or 0
    if existing:
        return False

    # Make sure service_status is pendiente.
    if order.service_status is None:
        order.service_status = ServiceStatus.PENDIENTE

    db.session.add(
        OrderStatusHistory(
            order_id=order.id,
            status=ServiceStatus.PENDIENTE,
            by_user_id=actor_user_id or order.user_id,
            notes="Trabajo creado tras pago confirmado.",
        )
    )
    db.session.commit()
    audit("tracking.job_created", actor_id=actor_user_id, target_id=order.id)
    return True


# ---------------------------------------------------------------------------
# Permission helpers
# ---------------------------------------------------------------------------


def _is_admin(user: User) -> bool:
    return getattr(user.role, "value", str(user.role)) == Role.ADMIN.value


def _is_assigned_taller(user: User, order: Order) -> bool:
    """True if the user is the approved taller assigned to this order."""
    role = getattr(user.role, "value", str(user.role))
    if role != Role.TALLER.value:
        return False
    profile = getattr(user, "workshop_profile", None)
    if not profile or profile.approval_status != ApprovalStatus.APPROVED:
        return False
    workshop = db.session.execute(
        db.select(Workshop).where(Workshop.user_id == user.id)
    ).scalar_one_or_none()
    if not workshop or not order.workshop_id:
        return False
    return int(workshop.id) == int(order.workshop_id)


def _is_owner(user: User, order: Order) -> bool:
    return int(user.id) == int(order.user_id)


def can_view(user: User, order: Order) -> bool:
    if not user or order is None:
        return False
    if _is_admin(user):
        return True
    if _is_owner(user, order):
        return True
    if _is_assigned_taller(user, order):
        return True
    return False


def can_transition(user: User, order: Order, *, to_status: ServiceStatus, reason: str) -> bool:
    """Authorization for a state transition.

    - Owner usuario: read-only -> always False.
    - Assigned approved taller: forward-only (pendiente->en_proceso, en_proceso->finalizado).
    - Admin: any direction; reverse transitions REQUIRE a non-empty reason.
    """
    if not user or order is None:
        return False

    current = order.service_status or ServiceStatus.PENDIENTE
    is_forward = FORWARD_TRANSITIONS.get(current) == to_status
    is_same = current == to_status
    if is_same:
        return False

    if _is_admin(user):
        if not is_forward and not (reason or "").strip():
            return False
        return True
    if _is_assigned_taller(user, order):
        return is_forward
    return False


# ---------------------------------------------------------------------------
# Transitions
# ---------------------------------------------------------------------------


def transition_job(
    *,
    order: Order,
    actor: User,
    to_status,
    reason: Optional[str] = None,
) -> OrderStatusHistory:
    """Move an Order's service_status forward (or admin-revert) and log it.

    Raises ``TrackingError`` on any policy violation. On success, commits
    the new ``OrderStatusHistory`` row, sends the user-facing
    ``notify_job_status_changed`` email, and additionally — when the new
    status is ``finalizado`` — sends ``notify_job_finalized_review_request``.
    """
    target = _coerce_status(to_status)
    reason_clean = (reason or "").strip()[:500]

    if order.status != OrderStatus.PAGADA:
        raise TrackingError("El pedido aún no está pagado.", status_code=409)

    current = order.service_status or ServiceStatus.PENDIENTE
    if current == target:
        raise TrackingError("El trabajo ya está en ese estado.", status_code=409)

    if not can_transition(actor, order, to_status=target, reason=reason_clean):
        # Map the failure reason to a precise error code where useful.
        if not _is_admin(actor) and not _is_assigned_taller(actor, order):
            raise TrackingError("No autorizado.", status_code=403)
        # Forward-only check for taller (could be skip-step too).
        if not _is_admin(actor):
            if FORWARD_TRANSITIONS.get(current) != target:
                raise TrackingError(
                    "Transición no permitida (forward-only).", status_code=409
                )
        # Admin reverse without reason.
        if _is_admin(actor) and not reason_clean and FORWARD_TRANSITIONS.get(current) != target:
            raise TrackingError(
                "El admin debe indicar un motivo para revertir el estado.",
                status_code=400,
            )
        raise TrackingError("Transición no permitida.", status_code=409)

    # Apply the transition.
    order.service_status = target
    history = OrderStatusHistory(
        order_id=order.id,
        status=target,
        by_user_id=actor.id,
        notes=reason_clean or None,
    )
    db.session.add(history)
    db.session.commit()

    audit(
        "tracking.transition",
        actor_id=actor.id,
        target_id=order.id,
        from_status=getattr(current, "value", str(current)),
        to_status=getattr(target, "value", str(target)),
        reason=reason_clean,
    )

    # Notifications (best-effort; logged inside notify_*).
    try:
        notif.notify_job_status_changed(order, current, target, actor)
        if target == ServiceStatus.FINALIZADO:
            owner = db.session.get(User, order.user_id)
            if owner:
                notif.notify_job_finalized_review_request(order, owner)
    except Exception:  # pragma: no cover — notifications never break the flow
        pass

    return history


# ---------------------------------------------------------------------------
# Listing helpers
# ---------------------------------------------------------------------------


def list_jobs_for_user(user_id: int, *, status: Optional[str] = None, page: int = 1, per_page: int = 20) -> dict:
    page = max(1, int(page or 1))
    base = (
        db.select(Order)
        .where(Order.user_id == user_id, Order.status == OrderStatus.PAGADA)
        .order_by(Order.paid_at.desc().nulls_last())
    )
    if status:
        try:
            sv = ServiceStatus(status)
            base = base.where(Order.service_status == sv)
        except ValueError:
            pass
    rows = list(db.session.execute(base).scalars().unique())
    start = (page - 1) * per_page
    return {
        "entries": rows[start : start + per_page],
        "total": len(rows),
        "page": page,
        "per_page": per_page,
    }


def list_jobs_for_workshop(workshop_id: int, *, status: Optional[str] = None, page: int = 1, per_page: int = 20) -> dict:
    page = max(1, int(page or 1))
    base = (
        db.select(Order)
        .where(Order.workshop_id == workshop_id, Order.status == OrderStatus.PAGADA)
        .order_by(Order.paid_at.desc().nulls_last())
    )
    if status:
        try:
            sv = ServiceStatus(status)
            base = base.where(Order.service_status == sv)
        except ValueError:
            pass
    rows = list(db.session.execute(base).scalars().unique())
    start = (page - 1) * per_page
    return {
        "entries": rows[start : start + per_page],
        "total": len(rows),
        "page": page,
        "per_page": per_page,
    }


def list_jobs_for_admin(*, status: Optional[str] = None, page: int = 1, per_page: int = 50) -> dict:
    page = max(1, int(page or 1))
    base = (
        db.select(Order)
        .where(Order.status == OrderStatus.PAGADA)
        .order_by(Order.paid_at.desc().nulls_last())
    )
    if status:
        try:
            sv = ServiceStatus(status)
            base = base.where(Order.service_status == sv)
        except ValueError:
            pass
    rows = list(db.session.execute(base).scalars().unique())
    start = (page - 1) * per_page
    return {
        "entries": rows[start : start + per_page],
        "total": len(rows),
        "page": page,
        "per_page": per_page,
    }


def get_history(order_id: int) -> list[OrderStatusHistory]:
    return list(
        db.session.execute(
            db.select(OrderStatusHistory)
            .where(OrderStatusHistory.order_id == order_id)
            .order_by(OrderStatusHistory.created_at.desc(), OrderStatusHistory.id.desc())
        ).scalars()
    )


# ---------------------------------------------------------------------------
# Reviews — N4 minimal feature (Lote 10)
# ---------------------------------------------------------------------------


def get_review_for_order(order_id: int) -> Optional[Review]:
    return db.session.execute(
        db.select(Review).where(Review.order_id == order_id)
    ).scalar_one_or_none()


def can_review(*, user: User, order: Order) -> bool:
    """The order owner may submit a review iff the job is finalizado AND no review exists yet."""
    if not user or order is None:
        return False
    if int(user.id) != int(order.user_id):
        return False
    if order.service_status != ServiceStatus.FINALIZADO:
        return False
    if get_review_for_order(order.id) is not None:
        return False
    return True


def submit_review(
    *, usuario: User, order: Order, rating: int, comentario: Optional[str] = None
) -> Review:
    """Persist a Review row and recompute the workshop's rating_avg.

    Idempotent enforcement is at the DB level — Review.order_id is UNIQUE,
    so a duplicate raises IntegrityError. We additionally guard with
    ``can_review`` so the route can present a clean 409.
    """
    if not can_review(user=usuario, order=order):
        raise TrackingError(
            "No podés dejar reseña aún (el trabajo no está finalizado o ya hay una).",
            status_code=409,
        )
    if order.workshop_id is None:
        raise TrackingError("Este pedido no tiene taller asignado.", status_code=409)

    rating_int = max(1, min(5, int(rating)))
    review = Review(
        order_id=order.id,
        user_id=usuario.id,
        workshop_id=int(order.workshop_id),
        rating=rating_int,
        comentario=(comentario or "").strip()[:1000] or None,
    )
    db.session.add(review)
    db.session.flush()

    # Recompute Workshop.rating_avg + rating_count.
    workshop = db.session.get(Workshop, int(order.workshop_id))
    if workshop is not None:
        agg = db.session.execute(
            db.select(
                db.func.count(Review.id), db.func.avg(Review.rating)
            ).where(Review.workshop_id == workshop.id)
        ).one()
        count, avg = int(agg[0] or 0), agg[1]
        workshop.rating_count = count
        workshop.rating_avg = (
            Decimal(str(round(float(avg), 2))) if avg is not None else Decimal("0")
        )

    db.session.commit()

    audit(
        "tracking.review_submitted",
        actor_id=usuario.id,
        target_id=order.id,
        rating=rating_int,
    )
    return review
