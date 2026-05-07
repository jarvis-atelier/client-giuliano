"""Quote services — request creation, response submission, atomic acceptance.

Atomic acceptance (per Lote 4 design / spec RF-CMP-04) is THE differential:
selecting a winning quote MUST in a single transaction:
    - mark the chosen Quote as ``seleccionada``
    - mark all sibling Quotes as ``rechazada``
    - mark the QuoteRequest as ``cerrada`` (with closed_at)
    - create the corresponding Order(status=creada) tied to the winning workshop

Any failure rolls the whole batch back; the user sees a flash and remains on
the comparison page. There is NO reversibility window per default N1 — selection
IS Order creation.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Iterable, Optional

from flask import abort
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.datastructures import FileStorage

from app.extensions import db
from app.models import (
    Order,
    OrderItem,
    Quote,
    QuoteRequest,
    QuoteRequestTarget,
    QuoteStatus,
    QRStatus,
    Urgencia,
    User,
    Vehicle,
    Workshop,
)
from app.models.enums import ItemType, OrderStatus, ServiceStatus
from app.services import notifications as notif
from app.utils.audit import audit
from app.utils.images import ImageValidationError, save_image


SPAM_GUARD_MAX_PER_DAY = 5
QUOTE_REQUEST_TTL_DAYS = 7
QUOTE_PER_PAGE = 20


class QuoteServiceError(Exception):
    """Domain error raised by quote services. Routes turn these into flashes."""

    def __init__(self, message: str, *, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _expired(at: Optional[datetime]) -> bool:
    """Compare a stored timestamp safely against now.

    SQLite strips timezone info on read; the column is declared tz-aware but
    we get back naive UTC. Normalize both sides to naive UTC for comparison.
    """
    if at is None:
        return False
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    naive = at.replace(tzinfo=None) if at.tzinfo else at
    return naive < now


# ============================================================================
# Validation helpers
# ============================================================================


def _coerce_urgencia(raw) -> Urgencia:
    if isinstance(raw, Urgencia):
        return raw
    try:
        return Urgencia(str(raw or "media"))
    except ValueError:
        return Urgencia.MEDIA


def _save_quote_photos(
    files: Iterable[FileStorage], owner_id: int, request_id: int
) -> list[str]:
    """Persist up to 3 photos under ``instance/uploads/quotes/<owner_id>/<request_id>/``.

    Returns the list of stored relative paths. Validation errors propagate.
    """
    paths: list[str] = []
    subdir = f"quotes/{owner_id}/{request_id}"
    for f in files:
        if not f or not getattr(f, "filename", ""):
            continue
        path = save_image(f.stream, subdir=subdir, claimed_mime=f.mimetype)
        if path:
            paths.append(path)
        if len(paths) >= 3:
            break
    return paths


def _user_can_quote_today(user_id: int) -> bool:
    """True if the user has fewer than SPAM_GUARD_MAX_PER_DAY non-draft requests in the last 24h."""
    cutoff = _utcnow() - timedelta(days=1)
    count = db.session.execute(
        db.select(db.func.count(QuoteRequest.id)).where(
            QuoteRequest.user_id == user_id,
            QuoteRequest.created_at >= cutoff,
            QuoteRequest.status != QRStatus.DRAFT,
        )
    ).scalar_one()
    return (count or 0) < SPAM_GUARD_MAX_PER_DAY


# ============================================================================
# Request creation
# ============================================================================


def create_quote_request(
    *,
    user_id: int,
    vehicle: Vehicle,
    descripcion: str,
    urgencia,
    target_workshop_ids: Iterable[int],
    photos: Iterable[FileStorage] = (),
) -> QuoteRequest:
    """Create a QuoteRequest in status ``abierta`` plus N targets in pending state.

    Caller must already have validated ownership of ``vehicle`` and that the
    user is in a ``usuario`` role. Returns the persisted request.

    Raises ``QuoteServiceError`` on:
      - daily spam cap exceeded (status_code=429)
      - empty / over-cap target list (status_code=400)
      - target workshops not found or not approved (status_code=400)
    """
    if not _user_can_quote_today(user_id):
        raise QuoteServiceError(
            f"Alcanzaste el límite de {SPAM_GUARD_MAX_PER_DAY} solicitudes por día. "
            "Probá mañana o cancelá una abierta.",
            status_code=429,
        )

    target_ids = list({int(w) for w in target_workshop_ids if w})
    if not target_ids:
        raise QuoteServiceError("Elegí al menos un taller.")
    if len(target_ids) > 5:
        raise QuoteServiceError("Máximo 5 talleres por solicitud.")

    workshops = list(
        db.session.execute(
            db.select(Workshop).where(
                Workshop.id.in_(target_ids), Workshop.approved == True  # noqa: E712
            )
        )
        .scalars()
        .unique()
    )
    if len(workshops) != len(target_ids):
        raise QuoteServiceError("Algún taller seleccionado no está disponible.")

    now = _utcnow()
    qr = QuoteRequest(
        user_id=user_id,
        vehicle_id=vehicle.id,
        descripcion=descripcion.strip(),
        fotos=[],
        urgencia=_coerce_urgencia(urgencia),
        status=QRStatus.ABIERTA,
        expires_at=now + timedelta(days=QUOTE_REQUEST_TTL_DAYS),
    )
    db.session.add(qr)
    db.session.flush()  # need qr.id for target rows + photo subdir

    photo_files = list(photos or [])
    if photo_files:
        try:
            qr.fotos = _save_quote_photos(photo_files, user_id, qr.id)
        except ImageValidationError:
            db.session.rollback()
            raise

    for w in workshops:
        db.session.add(
            QuoteRequestTarget(
                request_id=qr.id, workshop_id=w.id, notified_at=now
            )
        )

    db.session.commit()
    audit(
        "quote.request_created",
        actor_id=user_id,
        target_id=qr.id,
        targets=[w.id for w in workshops],
    )

    # Notify each target taller (best-effort).
    try:
        for w in workshops:
            taller_user = db.session.get(User, w.user_id) if hasattr(w, "user_id") else None
            if taller_user is None:
                continue
            notif.notify_quote_request_received_by_taller(qr, taller_user)
    except Exception:
        pass

    return qr


# ============================================================================
# Reads
# ============================================================================


def get_request_for_owner_or_404(user_id: int, request_id: int) -> QuoteRequest:
    qr = db.session.get(QuoteRequest, request_id)
    if not qr or qr.user_id != user_id:
        abort(404)
    return qr


def get_target_for_taller_or_404(workshop_id: int, request_id: int) -> QuoteRequestTarget:
    target = db.session.execute(
        db.select(QuoteRequestTarget).where(
            QuoteRequestTarget.request_id == request_id,
            QuoteRequestTarget.workshop_id == workshop_id,
        )
    ).scalar_one_or_none()
    if not target:
        abort(403)
    return target


def list_user_requests(user_id: int) -> list[QuoteRequest]:
    return list(
        db.session.execute(
            db.select(QuoteRequest)
            .where(QuoteRequest.user_id == user_id)
            .order_by(QuoteRequest.created_at.desc())
        ).scalars()
    )


def list_pending_for_taller(workshop_id: int, page: int = 1) -> dict:
    """Open requests targeted at the given workshop where the workshop has not yet quoted."""
    page = max(1, int(page or 1))
    per_page = QUOTE_PER_PAGE

    base = (
        db.select(QuoteRequest, QuoteRequestTarget)
        .join(QuoteRequestTarget, QuoteRequestTarget.request_id == QuoteRequest.id)
        .where(
            QuoteRequestTarget.workshop_id == workshop_id,
            QuoteRequest.status == QRStatus.ABIERTA,
        )
        .order_by(QuoteRequest.created_at.desc())
    )
    rows = list(db.session.execute(base).all())

    # Filter out requests where the workshop already submitted a (non-withdrawn) quote.
    own_quotes = {
        qid
        for (qid,) in db.session.execute(
            db.select(Quote.request_id).where(
                Quote.workshop_id == workshop_id,
                Quote.status.in_(
                    [
                        QuoteStatus.ENVIADA,
                        QuoteStatus.SELECCIONADA,
                        QuoteStatus.RECHAZADA,
                    ]
                ),
            )
        ).all()
    }
    pending = [(qr, t) for (qr, t) in rows if qr.id not in own_quotes]

    total = len(pending)
    start = (page - 1) * per_page
    end = start + per_page
    return {
        "entries": pending[start:end],
        "total": total,
        "page": page,
        "per_page": per_page,
    }


def list_responses_for_request(request_id: int) -> list[Quote]:
    """All non-withdrawn quotes for a request, ordered by precio asc by default."""
    return list(
        db.session.execute(
            db.select(Quote)
            .where(
                Quote.request_id == request_id,
                Quote.status.in_(
                    [
                        QuoteStatus.ENVIADA,
                        QuoteStatus.SELECCIONADA,
                        QuoteStatus.RECHAZADA,
                    ]
                ),
            )
            .order_by(Quote.precio_estimado.asc())
        )
        .scalars()
        .unique()
    )


# ============================================================================
# Response (taller submits a quote)
# ============================================================================


def submit_response(
    *,
    workshop: Workshop,
    request: QuoteRequest,
    precio: Decimal,
    descripcion: str,
    tiempo_dias: int,
    repuestos: Optional[list[dict]] = None,
) -> Quote:
    """Taller submits a quote. Enforces RF-Q-01..06 (one active quote, immutable, expiry-aware)."""
    if request.status != QRStatus.ABIERTA:
        raise QuoteServiceError("Esta solicitud ya no recibe cotizaciones.", status_code=410)

    if _expired(request.expires_at):
        raise QuoteServiceError("La solicitud expiró.", status_code=410)

    target = db.session.execute(
        db.select(QuoteRequestTarget).where(
            QuoteRequestTarget.request_id == request.id,
            QuoteRequestTarget.workshop_id == workshop.id,
        )
    ).scalar_one_or_none()
    if not target:
        raise QuoteServiceError("No estás invitado a esta cotización.", status_code=403)

    existing = db.session.execute(
        db.select(Quote).where(
            Quote.request_id == request.id,
            Quote.workshop_id == workshop.id,
            Quote.status.in_(
                [QuoteStatus.ENVIADA, QuoteStatus.SELECCIONADA, QuoteStatus.RECHAZADA]
            ),
        )
    ).scalar_one_or_none()
    if existing:
        raise QuoteServiceError("Ya enviaste una cotización para esta solicitud.", status_code=409)

    quote = Quote(
        request_id=request.id,
        workshop_id=workshop.id,
        precio_estimado=Decimal(str(precio)),
        descripcion_trabajo=descripcion.strip(),
        tiempo_estimado_dias=int(tiempo_dias),
        repuestos_sugeridos=repuestos or [],
        status=QuoteStatus.ENVIADA,
        validity_until=request.expires_at,
    )
    db.session.add(quote)

    target.responded_at = _utcnow()

    db.session.commit()
    audit(
        "quote.response_submitted",
        actor_id=workshop.user_id,
        target_id=request.id,
        quote_id=quote.id,
    )

    # Notify the request owner that they have a response.
    try:
        owner = db.session.get(User, request.user_id)
        if owner:
            notif.notify_quote_response_received_by_user(quote, owner)
    except Exception:
        pass

    return quote


# ============================================================================
# Comparison metrics
# ============================================================================


def get_quote_metrics(quotes: Iterable[Quote]) -> dict:
    """Compute price + time stats over a set of quotes."""
    qs = [q for q in quotes if q.status == QuoteStatus.ENVIADA]
    if not qs:
        return {
            "count": 0,
            "min_precio": None,
            "max_precio": None,
            "avg_precio": None,
            "min_tiempo": None,
            "max_tiempo": None,
            "best_quote_id": None,
            "fastest_quote_id": None,
        }

    precios = [float(q.precio_estimado) for q in qs]
    tiempos = [int(q.tiempo_estimado_dias) for q in qs]
    avg = sum(precios) / len(precios)

    min_q = min(qs, key=lambda q: float(q.precio_estimado))
    fast_q = min(qs, key=lambda q: int(q.tiempo_estimado_dias))

    return {
        "count": len(qs),
        "min_precio": min(precios),
        "max_precio": max(precios),
        "avg_precio": avg,
        "min_tiempo": min(tiempos),
        "max_tiempo": max(tiempos),
        "best_quote_id": min_q.id,
        "fastest_quote_id": fast_q.id,
    }


def sort_quotes(quotes: list[Quote], *, sort: str) -> list[Quote]:
    """Sort quotes by ``precio|rating|tiempo`` for the comparison view."""
    workshops_by_id = {
        w.id: w
        for w in db.session.execute(
            db.select(Workshop).where(
                Workshop.id.in_([q.workshop_id for q in quotes])
            )
        ).scalars()
    }

    def rating_key(q: Quote) -> float:
        w = workshops_by_id.get(q.workshop_id)
        return -(float(w.rating_avg) if w and w.rating_avg else 0.0)

    if sort == "rating":
        quotes.sort(key=lambda q: (rating_key(q), float(q.precio_estimado)))
    elif sort == "tiempo":
        quotes.sort(key=lambda q: (int(q.tiempo_estimado_dias), float(q.precio_estimado)))
    elif sort == "distancia":
        # Distance support is best-effort: rely on workshop city/barrio order absent geo on QR.
        quotes.sort(key=lambda q: (workshops_by_id.get(q.workshop_id).ciudad if workshops_by_id.get(q.workshop_id) else ""))
    else:  # default: precio asc
        quotes.sort(key=lambda q: float(q.precio_estimado))
    return quotes


# ============================================================================
# Atomic acceptance — THE differential
# ============================================================================


def accept_quote(*, user_id: int, request_id: int, quote_id: int) -> Order:
    """Atomically accept a quote and create the resulting Order.

    Steps inside one transaction (rollback on any failure):
      1. Re-fetch QuoteRequest and validate owner + status=='abierta'.
      2. Validate the chosen Quote belongs to the request, status=='enviada',
         and validity not expired.
      3. Mark losing quotes ``rechazada``, mark winner ``seleccionada``.
      4. Mark request ``cerrada`` + set closed_at.
      5. Create Order(status=creada, workshop_id=winner.workshop_id, quote_id,
         total=winner.precio, plus a single OrderItem(type=service)).
      6. Commit.

    Any exception → rollback + QuoteServiceError raised.
    """
    qr = db.session.get(QuoteRequest, request_id)
    if not qr or qr.user_id != user_id:
        raise QuoteServiceError("No encontramos esa solicitud.", status_code=404)

    if qr.status != QRStatus.ABIERTA:
        raise QuoteServiceError(
            "La solicitud ya está cerrada. No podés cambiar la selección.",
            status_code=409,
        )

    chosen: Optional[Quote] = next(
        (q for q in qr.quotes if q.id == int(quote_id)), None
    )
    if chosen is None:
        raise QuoteServiceError("Esa cotización no pertenece a la solicitud.", status_code=404)
    if chosen.status != QuoteStatus.ENVIADA:
        raise QuoteServiceError("La cotización elegida ya no está disponible.", status_code=409)
    if _expired(chosen.validity_until):
        raise QuoteServiceError("La validez de esta cotización venció.", status_code=410)

    workshop = db.session.get(Workshop, chosen.workshop_id)
    if workshop is None or not workshop.approved:
        raise QuoteServiceError("El taller no está disponible.", status_code=409)

    now = _utcnow()
    try:
        # Atomic block — savepoint via session.begin_nested so existing tx is preserved.
        with db.session.begin_nested():
            for q in qr.quotes:
                if q.id == chosen.id:
                    q.status = QuoteStatus.SELECCIONADA
                else:
                    if q.status == QuoteStatus.ENVIADA:
                        q.status = QuoteStatus.RECHAZADA

            qr.status = QRStatus.CERRADA
            qr.closed_at = now

            order = Order(
                user_id=user_id,
                quote_id=chosen.id,
                workshop_id=workshop.id,
                total=Decimal(str(chosen.precio_estimado)),
                comision=Decimal("0"),
                status=OrderStatus.CREADA,
                service_status=ServiceStatus.PENDIENTE,
            )
            db.session.add(order)
            db.session.flush()  # need order.id for the item

            db.session.add(
                OrderItem(
                    order_id=order.id,
                    type=ItemType.SERVICE,
                    ref_id=chosen.id,
                    descripcion=f"{workshop.nombre} — {chosen.descripcion_trabajo[:200]}",
                    qty=1,
                    precio_unit=Decimal(str(chosen.precio_estimado)),
                    subtotal=Decimal(str(chosen.precio_estimado)),
                )
            )

        db.session.commit()
    except SQLAlchemyError as e:  # pragma: no cover — defensive
        db.session.rollback()
        raise QuoteServiceError(
            "No pudimos completar la selección. Intentalo de nuevo.",
            status_code=500,
        ) from e

    audit(
        "quote.accepted",
        actor_id=user_id,
        target_id=qr.id,
        winner_quote_id=chosen.id,
        workshop_id=workshop.id,
        order_id=order.id,
    )

    # Notify the winning taller (CTA: get ready) and the rejected ones.
    try:
        winner_user = db.session.get(User, workshop.user_id)
        if winner_user:
            notif.notify_quote_accepted_to_taller(chosen, winner_user)

        loser_workshop_ids = [
            q.workshop_id for q in qr.quotes if q.id != chosen.id and q.status == QuoteStatus.RECHAZADA
        ]
        if loser_workshop_ids:
            losers = list(
                db.session.execute(
                    db.select(Workshop).where(Workshop.id.in_(loser_workshop_ids))
                ).scalars()
            )
            for w in losers:
                loser_user = db.session.get(User, w.user_id)
                if loser_user is None:
                    continue
                # Find the corresponding quote object for context.
                lost_quote = next((q for q in qr.quotes if q.workshop_id == w.id), None)
                notif.notify_quote_rejected_to_taller(lost_quote, loser_user)
    except Exception:
        pass

    return order


# ============================================================================
# Expiry CLI helper
# ============================================================================


def expire_open_quote_requests() -> int:
    """Mark all expired ``abierta`` requests as ``cerrada_por_expiracion``.

    Called by ``flask cli expire-quotes``. Idempotent — re-running on the same
    set of rows is a no-op. Returns the number of rows touched.
    """
    now = _utcnow()
    candidates: list[QuoteRequest] = list(
        db.session.execute(
            db.select(QuoteRequest).where(
                QuoteRequest.status == QRStatus.ABIERTA,
                QuoteRequest.expires_at != None,  # noqa: E711
            )
        )
        .scalars()
        .unique()
    )
    qrs = [qr for qr in candidates if _expired(qr.expires_at)]
    if not qrs:
        return 0

    for qr in qrs:
        qr.status = QRStatus.CERRADA_POR_EXPIRACION
        qr.closed_at = now
        for q in qr.quotes:
            if q.status == QuoteStatus.ENVIADA:
                q.status = QuoteStatus.EXPIRADA

    db.session.commit()
    audit("quote.bulk_expired", count=len(qrs))

    # Notify owners of the expired requests.
    try:
        for qr in qrs:
            owner = db.session.get(User, qr.user_id)
            if owner:
                notif.notify_quote_expired_to_user(qr, owner)
    except Exception:
        pass

    return len(qrs)


# ============================================================================
# Owner-initiated cancellation
# ============================================================================


def cancel_quote_request_by_owner(request_id: int, user_id: int) -> QuoteRequest:
    """Owner cancels their own request before any quote has been accepted.

    Allowed only while ``status == ABIERTA`` — once accepted, an Order exists
    and the cancellation flow is handled by the order/checkout layer instead.

    Steps (atomic):
      1. Validate ownership + status == abierta.
      2. Mark all ``enviada`` sibling quotes as ``expirada`` (they no longer apply).
      3. Mark the request ``cancelada`` + set closed_at.
      4. Commit.
      5. Best-effort notification to all targeted talleres.
    """
    qr = db.session.get(QuoteRequest, request_id)
    if not qr or qr.user_id != user_id:
        raise QuoteServiceError("No encontramos esa solicitud.", status_code=404)

    if qr.status != QRStatus.ABIERTA:
        raise QuoteServiceError(
            "Esta solicitud ya no se puede cancelar.",
            status_code=409,
        )

    now = _utcnow()
    try:
        with db.session.begin_nested():
            for q in qr.quotes:
                if q.status == QuoteStatus.ENVIADA:
                    q.status = QuoteStatus.EXPIRADA
            qr.status = QRStatus.CANCELADA
            qr.closed_at = now
        db.session.commit()
    except SQLAlchemyError as e:  # pragma: no cover — defensive
        db.session.rollback()
        raise QuoteServiceError(
            "No pudimos cancelar la solicitud. Intentalo de nuevo.",
            status_code=500,
        ) from e

    audit("quote.cancelled_by_owner", actor_id=user_id, target_id=qr.id)

    # Best-effort notification to all targeted talleres so they know the
    # request is off their pending queue.
    try:
        target_workshop_ids = [t.workshop_id for t in qr.targets]
        if target_workshop_ids:
            workshops = list(
                db.session.execute(
                    db.select(Workshop).where(Workshop.id.in_(target_workshop_ids))
                ).scalars()
            )
            for w in workshops:
                taller_user = db.session.get(User, w.user_id)
                if taller_user is None:
                    continue
                notif.notify_quote_cancelled_to_taller(qr, taller_user)
    except Exception:
        pass

    return qr
