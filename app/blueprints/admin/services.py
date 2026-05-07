"""Admin services — dashboard metrics, paginated listings, audit log reader.

Single-purpose helpers for the Phase 12 admin panel. All queries are read-only;
mutations (suspend / activate / approve / reject / part edit) live in routes.py
because they're tiny CRUD blobs that belong with their HTTP handler.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Optional

from flask import current_app
from sqlalchemy import func, or_, select

from app.extensions import db
from app.models import (
    ApprovalStatus,
    NotificationLog,
    Order,
    OrderStatus,
    Part,
    QRStatus,
    QuoteRequest,
    Role,
    Store,
    StoreProfile,
    Transaction,
    User,
    UserStatus,
    Workshop,
    WorkshopProfile,
)


PER_PAGE = 20


# ---------------------------------------------------------------------------
# Pagination dataclass — mirrors the shape used in tracking + parts.
# ---------------------------------------------------------------------------


@dataclass
class Page:
    entries: list
    total: int
    page: int
    per_page: int

    @property
    def pages(self) -> int:
        if not self.per_page:
            return 1
        full, rest = divmod(self.total, self.per_page)
        return max(1, full + (1 if rest else 0))

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def has_prev(self) -> bool:
        return self.page > 1


def _paginate(query, page: int, per_page: int = PER_PAGE) -> Page:
    page = max(1, page)
    total = db.session.execute(
        select(func.count()).select_from(query.subquery())
    ).scalar_one()
    entries = db.session.execute(
        query.limit(per_page).offset((page - 1) * per_page)
    ).scalars().all()
    return Page(entries=list(entries), total=int(total or 0), page=page, per_page=per_page)


# ---------------------------------------------------------------------------
# Dashboard metrics — single query batch for the home view.
# ---------------------------------------------------------------------------


def _count(stmt) -> int:
    return int(db.session.execute(stmt).scalar_one() or 0)


def get_dashboard_metrics() -> dict[str, Any]:
    """Aggregate counters + sums for the admin dashboard.

    Cheap on PMV-scale data (a few hundred rows). Single function so the
    template stays declarative.
    """
    now = datetime.now(timezone.utc)
    thirty_days_ago = now - timedelta(days=30)
    today_start = datetime(now.year, now.month, now.day, tzinfo=timezone.utc)

    users_total = _count(select(func.count()).select_from(User))
    users_active = _count(
        select(func.count()).select_from(User).where(User.status == UserStatus.ACTIVE)
    )
    users_active_today = _count(
        select(func.count())
        .select_from(User)
        .where(User.last_login_at.is_not(None), User.last_login_at >= today_start)
    )

    talleres_approved = _count(
        select(func.count())
        .select_from(WorkshopProfile)
        .where(WorkshopProfile.approval_status == ApprovalStatus.APPROVED)
    )
    talleres_pending = _count(
        select(func.count())
        .select_from(WorkshopProfile)
        .where(WorkshopProfile.approval_status == ApprovalStatus.PENDING)
    )

    tiendas_approved = _count(
        select(func.count())
        .select_from(StoreProfile)
        .where(StoreProfile.approval_status == ApprovalStatus.APPROVED)
    )
    tiendas_pending = _count(
        select(func.count())
        .select_from(StoreProfile)
        .where(StoreProfile.approval_status == ApprovalStatus.PENDING)
    )

    qr_30d = _count(
        select(func.count())
        .select_from(QuoteRequest)
        .where(QuoteRequest.created_at >= thirty_days_ago)
    )
    qr_cerradas = _count(
        select(func.count())
        .select_from(QuoteRequest)
        .where(QuoteRequest.status == QRStatus.CERRADA)
    )

    paid_orders = _count(
        select(func.count())
        .select_from(Order)
        .where(Order.status == OrderStatus.PAGADA)
    )
    txs_total = _count(select(func.count()).select_from(Transaction))

    # Sums
    paid_total = db.session.execute(
        select(func.coalesce(func.sum(Order.total), 0)).where(
            Order.status == OrderStatus.PAGADA
        )
    ).scalar_one() or 0
    paid_comision = db.session.execute(
        select(func.coalesce(func.sum(Order.comision), 0)).where(
            Order.status == OrderStatus.PAGADA
        )
    ).scalar_one() or 0

    parts_total = _count(select(func.count()).select_from(Part))
    parts_active = _count(
        select(func.count()).select_from(Part).where(Part.active.is_(True))
    )

    return {
        "users_total": users_total,
        "users_active": users_active,
        "users_active_today": users_active_today,
        "talleres_approved": talleres_approved,
        "talleres_pending": talleres_pending,
        "tiendas_approved": tiendas_approved,
        "tiendas_pending": tiendas_pending,
        "qr_30d": qr_30d,
        "qr_cerradas": qr_cerradas,
        "paid_orders": paid_orders,
        "txs_total": txs_total,
        "paid_total": Decimal(str(paid_total)),
        "paid_comision": Decimal(str(paid_comision)),
        "parts_total": parts_total,
        "parts_active": parts_active,
    }


# ---------------------------------------------------------------------------
# Listings — paginated.
# ---------------------------------------------------------------------------


def list_users(
    *,
    role: Optional[str] = None,
    status: Optional[str] = None,
    q: Optional[str] = None,
    page: int = 1,
) -> Page:
    stmt = select(User).order_by(User.created_at.desc())
    if role:
        stmt = stmt.where(User.role == Role(role))
    if status:
        stmt = stmt.where(User.status == UserStatus(status))
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(func.lower(User.email).like(like))
    return _paginate(stmt, page)


def list_businesses(
    *,
    type: Optional[str] = None,
    approval_status: Optional[str] = None,
    q: Optional[str] = None,
    page: int = 1,
    only_pending: bool = False,
) -> Page:
    """Return a unified, paginated list of WorkshopProfile + StoreProfile rows.

    Returns a list of tuples ``(profile, user, kind, business)`` where ``kind``
    is ``'taller'`` or ``'tienda'``. We sort by ``created_at desc`` after
    merging the two legs in Python (PMV scale). For PMV this is fine: pending
    queues stay small.
    """
    rows: list[tuple[Any, User, str, Any]] = []

    want_taller = type in (None, "", "taller")
    want_tienda = type in (None, "", "tienda")

    if want_taller:
        wp_stmt = select(WorkshopProfile, User).join(User, User.id == WorkshopProfile.user_id)
        if approval_status:
            wp_stmt = wp_stmt.where(WorkshopProfile.approval_status == ApprovalStatus(approval_status))
        elif only_pending:
            wp_stmt = wp_stmt.where(WorkshopProfile.approval_status == ApprovalStatus.PENDING)
        if q:
            like = f"%{q.strip().lower()}%"
            wp_stmt = wp_stmt.where(func.lower(User.email).like(like))
        for prof, user in db.session.execute(wp_stmt).all():
            workshop = db.session.execute(
                select(Workshop).where(Workshop.user_id == user.id)
            ).scalar_one_or_none()
            rows.append((prof, user, "taller", workshop))

    if want_tienda:
        sp_stmt = select(StoreProfile, User).join(User, User.id == StoreProfile.user_id)
        if approval_status:
            sp_stmt = sp_stmt.where(StoreProfile.approval_status == ApprovalStatus(approval_status))
        elif only_pending:
            sp_stmt = sp_stmt.where(StoreProfile.approval_status == ApprovalStatus.PENDING)
        if q:
            like = f"%{q.strip().lower()}%"
            sp_stmt = sp_stmt.where(func.lower(User.email).like(like))
        for prof, user in db.session.execute(sp_stmt).all():
            store = db.session.execute(
                select(Store).where(Store.user_id == user.id)
            ).scalar_one_or_none()
            rows.append((prof, user, "tienda", store))

    rows.sort(key=lambda r: r[0].created_at, reverse=True)
    total = len(rows)
    page = max(1, page)
    start = (page - 1) * PER_PAGE
    return Page(entries=rows[start : start + PER_PAGE], total=total, page=page, per_page=PER_PAGE)


def list_transactions(
    *,
    status: Optional[str] = None,
    from_date: Optional[str] = None,
    to_date: Optional[str] = None,
    page: int = 1,
) -> tuple[Page, dict[str, Decimal]]:
    stmt = select(Transaction).order_by(Transaction.created_at.desc())
    if status:
        stmt = stmt.where(Transaction.status == status)
    if from_date:
        try:
            d = datetime.strptime(from_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            stmt = stmt.where(Transaction.created_at >= d)
        except ValueError:
            pass
    if to_date:
        try:
            d = datetime.strptime(to_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            d = d + timedelta(days=1)
            stmt = stmt.where(Transaction.created_at < d)
        except ValueError:
            pass
    page_obj = _paginate(stmt, page)

    total_amount = db.session.execute(
        select(func.coalesce(func.sum(Transaction.monto), 0)).select_from(Transaction)
    ).scalar_one() or 0
    total_comision = db.session.execute(
        select(func.coalesce(func.sum(Order.comision), 0))
        .select_from(Order)
        .where(Order.status == OrderStatus.PAGADA)
    ).scalar_one() or 0

    return page_obj, {
        "amount": Decimal(str(total_amount)),
        "comision": Decimal(str(total_comision)),
    }


def list_parts(
    *,
    q: Optional[str] = None,
    only_inactive: bool = False,
    page: int = 1,
) -> Page:
    stmt = select(Part).order_by(Part.created_at.desc())
    if q:
        like = f"%{q.strip().lower()}%"
        stmt = stmt.where(
            or_(
                func.lower(Part.nombre).like(like),
                func.lower(Part.marca).like(like),
                func.lower(Part.sku).like(like),
            )
        )
    if only_inactive:
        stmt = stmt.where(Part.active.is_(False))
    return _paginate(stmt, page)


# ---------------------------------------------------------------------------
# Audit log reader — JSON-lines from instance/audit.log.
# ---------------------------------------------------------------------------


def read_audit_log(
    limit: int = 500, *, event_filter: Optional[str] = None
) -> list[dict[str, Any]]:
    """Read up to ``limit`` most recent lines from ``instance/audit.log``.

    Each line is a JSON object emitted by ``app.utils.audit.audit``. Bad lines
    are skipped silently (we can't fail loudly on a moderation viewer).

    When ``event_filter`` is provided we filter by exact ``event`` value AFTER
    parsing (so the event-type dropdown sees the freshest data).
    Only the CURRENT ``audit.log`` is read; rotated archives are out of scope.
    """
    log_path = Path(current_app.instance_path) / "audit.log"
    if not log_path.exists():
        return []

    try:
        with log_path.open("r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return []

    parsed: list[dict[str, Any]] = []
    for line in reversed(lines):
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if event_filter and obj.get("event") != event_filter:
            continue
        parsed.append(obj)
        if len(parsed) >= limit:
            break
    return parsed


def list_audit_event_types() -> list[str]:
    """Distinct ``event`` values present in the current ``instance/audit.log``.

    Reads the whole file once. PMV scale is small; if this ever gets hot we
    cache the result for a few seconds.
    """
    log_path = Path(current_app.instance_path) / "audit.log"
    if not log_path.exists():
        return []
    try:
        with log_path.open("r", encoding="utf-8") as fh:
            lines = fh.readlines()
    except OSError:
        return []

    seen: set[str] = set()
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        ev = obj.get("event")
        if isinstance(ev, str):
            seen.add(ev)
    return sorted(seen)


# ---------------------------------------------------------------------------
# Email log reader — DB-backed NotificationLog.
# ---------------------------------------------------------------------------


def list_email_log(*, status: Optional[str] = None, page: int = 1) -> Page:
    stmt = select(NotificationLog).order_by(NotificationLog.created_at.desc())
    if status:
        from app.models.enums import EmailStatus

        try:
            stmt = stmt.where(NotificationLog.status == EmailStatus(status))
        except ValueError:
            pass
    return _paginate(stmt, page)
