"""Tracking blueprint routes — service-job lifecycle (Phase 10).

Routes:
    GET  /jobs                    — usuario sees their paid orders (filterable)
    GET  /dashboard/jobs          — taller sees jobs assigned to them
    GET  /jobs/<id>               — detail view (timeline)
    POST /jobs/<id>/transition    — taller (or admin) moves the state machine
    GET  /admin/jobs              — admin full list with filters
"""
from __future__ import annotations

from flask import (
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)
from flask_login import current_user, login_required

from app.blueprints.tracking import bp
from app.blueprints.tracking.forms import ReviewForm, TransitionForm
from app.blueprints.tracking.services import (
    TrackingError,
    can_review,
    can_transition,
    can_view,
    get_history,
    get_review_for_order,
    list_jobs_for_admin,
    list_jobs_for_user,
    list_jobs_for_workshop,
    submit_review,
    transition_job,
)
from app.blueprints.workshops.services import get_workshop_for_user
from app.extensions import db
from app.models import (
    ApprovalStatus,
    Order,
    Role,
    ServiceStatus,
    Workshop,
)
from app.utils.decorators import admin_required, approved_required, role_required


# ---------------------------------------------------------------------------
# Listing — usuario
# ---------------------------------------------------------------------------


@bp.get("/jobs")
@login_required
def index():
    """Trabajos del usuario logueado o del taller asignado, según rol."""
    role = getattr(current_user.role, "value", str(current_user.role))
    status = (request.args.get("status") or "").strip().lower() or None
    page = max(1, request.args.get("page", default=1, type=int) or 1)

    if role == Role.USUARIO.value:
        result = list_jobs_for_user(current_user.id, status=status, page=page)
        return render_template(
            "tracking/list.html",
            result=result,
            status=status,
            view="usuario",
        )
    if role == Role.ADMIN.value:
        return redirect(url_for("tracking.admin_index"))
    if role == Role.TALLER.value:
        return redirect(url_for("tracking.dashboard"))
    abort(403)


# ---------------------------------------------------------------------------
# Listing — taller dashboard
# ---------------------------------------------------------------------------


@bp.get("/dashboard/jobs")
@login_required
@role_required("taller")
@approved_required
def dashboard():
    workshop = get_workshop_for_user(current_user.id)
    if not workshop:
        flash("Necesitás completar el perfil del taller primero.", "info")
        return redirect(url_for("workshops.edit_profile"))

    status = (request.args.get("status") or "").strip().lower() or None
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    result = list_jobs_for_workshop(workshop.id, status=status, page=page)
    return render_template(
        "dashboard/jobs.html",
        result=result,
        status=status,
        workshop=workshop,
    )


# ---------------------------------------------------------------------------
# Detail
# ---------------------------------------------------------------------------


def _load_order_or_404(order_id: int) -> Order:
    order = db.session.get(Order, int(order_id))
    if not order:
        abort(404)
    return order


@bp.get("/jobs/<int:order_id>")
@login_required
def detail(order_id: int):
    order = _load_order_or_404(order_id)
    if not can_view(current_user, order):
        abort(404)

    history = get_history(order.id)
    workshop = (
        db.session.get(Workshop, order.workshop_id) if order.workshop_id else None
    )
    transition_form = TransitionForm()
    review_form = ReviewForm()
    existing_review = get_review_for_order(order.id)

    # Compute which transitions are visible to this user.
    role = getattr(current_user.role, "value", str(current_user.role))
    is_admin = role == Role.ADMIN.value
    is_owner = int(current_user.id) == int(order.user_id)
    is_assigned_taller = (
        role == Role.TALLER.value
        and current_user.workshop_profile is not None
        and current_user.workshop_profile.approval_status == ApprovalStatus.APPROVED
        and workshop is not None
        and workshop.user_id == current_user.id
    )

    can_submit_review = can_review(user=current_user, order=order)

    return render_template(
        "tracking/detail.html",
        order=order,
        history=history,
        workshop=workshop,
        transition_form=transition_form,
        review_form=review_form,
        existing_review=existing_review,
        can_submit_review=can_submit_review,
        is_admin=is_admin,
        is_owner=is_owner,
        is_assigned_taller=is_assigned_taller,
        ServiceStatus=ServiceStatus,
    )


# ---------------------------------------------------------------------------
# Transition
# ---------------------------------------------------------------------------


@bp.post("/jobs/<int:order_id>/transition")
@login_required
def transition(order_id: int):
    order = _load_order_or_404(order_id)
    if not can_view(current_user, order):
        abort(404)

    form = TransitionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado, intentá de nuevo.", "error")
        return redirect(url_for("tracking.detail", order_id=order.id))

    try:
        transition_job(
            order=order,
            actor=current_user,
            to_status=(form.to_status.data or "").strip().lower(),
            reason=form.reason.data or "",
        )
    except TrackingError as e:
        flash(e.message, "error")
        return redirect(url_for("tracking.detail", order_id=order.id))

    flash("Estado actualizado.", "success")
    return redirect(url_for("tracking.detail", order_id=order.id))


# ---------------------------------------------------------------------------
# Reviews — N4 minimal feature (Lote 10)
# ---------------------------------------------------------------------------


@bp.post("/jobs/<int:order_id>/review")
@login_required
def review(order_id: int):
    order = _load_order_or_404(order_id)
    if not can_view(current_user, order):
        abort(404)

    form = ReviewForm()
    if not form.validate_on_submit():
        flash("Revisá la puntuación y volvé a enviar.", "error")
        return redirect(url_for("tracking.detail", order_id=order.id))

    try:
        submit_review(
            usuario=current_user,
            order=order,
            rating=form.rating.data or 0,
            comentario=form.comentario.data or "",
        )
    except TrackingError as e:
        flash(e.message, "error")
        return redirect(url_for("tracking.detail", order_id=order.id))

    flash("Gracias por tu reseña.", "success")
    return redirect(url_for("tracking.detail", order_id=order.id))


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------


@bp.get("/admin/jobs")
@login_required
@admin_required
def admin_index():
    status = (request.args.get("status") or "").strip().lower() or None
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    result = list_jobs_for_admin(status=status, page=page)
    return render_template(
        "admin/jobs.html",
        result=result,
        status=status,
    )
