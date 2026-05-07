"""Admin blueprint routes — Phase 12.

ALL routes guarded by ``@admin_required`` (raises 403 for non-admin sessions
and redirects anonymous users to login).

Routes:
    GET  /admin                              — dashboard home
    GET  /admin/users                        — paginated user list with filters
    GET  /admin/users/<id>                   — user detail
    POST /admin/users/<id>/suspend           — suspend account
    POST /admin/users/<id>/activate          — re-activate suspended account
    POST /admin/users/<id>/role              — change role (admin escalation)
    GET  /admin/businesses/pending           — pending taller/tienda queue
    GET  /admin/businesses                   — full business list with filters
    POST /admin/businesses/<user_id>/approve — approve pending business
    POST /admin/businesses/<user_id>/reject  — reject pending business with reason
    GET  /admin/transactions                 — paginated transactions + summary
    GET  /admin/parts                        — canonical parts moderation list
    GET  /admin/parts/<id>/edit              — edit part
    POST /admin/parts/<id>/edit              — save edits
    POST /admin/parts/<id>/toggle            — flip ``active``
    POST /admin/parts/<id>/delete            — hard-delete (with confirmation modal)
    GET  /admin/audit-log                    — JSON-lines reader
    GET  /admin/email-log                    — NotificationLog viewer

The legacy ``/admin/jobs`` GET (Lote 7) lives in the tracking blueprint at
``tracking.admin_index`` — Lote 8 just confirms the @admin_required guard and
re-styles the template.
"""
from __future__ import annotations

from datetime import datetime, timezone

from flask import abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.blueprints.admin import bp
from app.blueprints.admin.forms import (
    BusinessSearchForm,
    EditPartForm,
    RejectBusinessForm,
    RoleChangeForm,
    TransactionFilterForm,
    UserActionForm,
    UserSearchForm,
)
from app.blueprints.admin.services import (
    PER_PAGE,
    get_dashboard_metrics,
    list_audit_event_types,
    list_businesses,
    list_email_log,
    list_parts,
    list_transactions,
    list_users,
    read_audit_log,
)
from app.blueprints.auth.services import approve_account, reject_account
from app.extensions import db
from app.models import (
    ApprovalStatus,
    Part,
    Role,
    User,
    UserStatus,
)
from app.utils.audit import audit
from app.utils.decorators import admin_required


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@bp.get("/")
@login_required
@admin_required
def index():
    metrics = get_dashboard_metrics()
    return render_template("admin/dashboard.html", metrics=metrics)


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------


@bp.get("/users")
@login_required
@admin_required
def users_list():
    form = UserSearchForm(request.args)
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    role = (request.args.get("role") or "").strip() or None
    status = (request.args.get("status") or "").strip() or None
    q = (request.args.get("q") or "").strip() or None

    result = list_users(role=role, status=status, q=q, page=page)
    action_form = UserActionForm()
    return render_template(
        "admin/users_list.html",
        form=form,
        result=result,
        role=role,
        status=status,
        q=q,
        action_form=action_form,
    )


@bp.get("/users/<int:user_id>")
@login_required
@admin_required
def users_detail(user_id: int):
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    action_form = UserActionForm()
    role_form = RoleChangeForm(new_role=user.role.value if user.role else "usuario")
    return render_template(
        "admin/users_detail.html",
        user=user,
        action_form=action_form,
        role_form=role_form,
    )


@bp.post("/users/<int:user_id>/suspend")
@login_required
@admin_required
def users_suspend(user_id: int):
    form = UserActionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado.", "error")
        return redirect(url_for("admin.users_detail", user_id=user_id))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    if user.id == current_user.id:
        flash("No podés suspenderte a vos mismo.", "error")
        return redirect(url_for("admin.users_detail", user_id=user_id))
    user.status = UserStatus.SUSPENDED
    db.session.commit()
    audit("admin.user_suspended", actor_id=current_user.id, target_id=user.id)
    flash(f"Cuenta {user.email} suspendida.", "success")
    return redirect(url_for("admin.users_detail", user_id=user_id))


@bp.post("/users/<int:user_id>/activate")
@login_required
@admin_required
def users_activate(user_id: int):
    form = UserActionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado.", "error")
        return redirect(url_for("admin.users_detail", user_id=user_id))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    user.status = UserStatus.ACTIVE
    db.session.commit()
    audit("admin.user_activated", actor_id=current_user.id, target_id=user.id)
    flash(f"Cuenta {user.email} activada.", "success")
    return redirect(url_for("admin.users_detail", user_id=user_id))


@bp.post("/users/<int:user_id>/role")
@login_required
@admin_required
def users_change_role(user_id: int):
    form = RoleChangeForm()
    if not form.validate_on_submit():
        flash("Formulario inválido.", "error")
        return redirect(url_for("admin.users_detail", user_id=user_id))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    new_role = (form.new_role.data or "").strip().lower()
    if new_role not in {r.value for r in Role}:
        flash("Rol inválido.", "error")
        return redirect(url_for("admin.users_detail", user_id=user_id))
    old_role = user.role.value if user.role else None
    user.role = Role(new_role)
    db.session.commit()
    audit(
        "admin.user_role_changed",
        actor_id=current_user.id,
        target_id=user.id,
        old_role=old_role,
        new_role=new_role,
    )
    flash(f"Rol actualizado a {new_role}.", "success")
    return redirect(url_for("admin.users_detail", user_id=user_id))


# ---------------------------------------------------------------------------
# Businesses (taller / tienda)
# ---------------------------------------------------------------------------


@bp.get("/businesses/pending")
@login_required
@admin_required
def businesses_pending():
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    result = list_businesses(only_pending=True, page=page)
    reject_form = RejectBusinessForm()
    action_form = UserActionForm()
    return render_template(
        "admin/businesses_pending.html",
        result=result,
        reject_form=reject_form,
        action_form=action_form,
    )


@bp.get("/businesses")
@login_required
@admin_required
def businesses_list():
    form = BusinessSearchForm(request.args)
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    type_ = (request.args.get("type") or "").strip() or None
    approval = (request.args.get("approval_status") or "").strip() or None
    q = (request.args.get("q") or "").strip() or None
    result = list_businesses(type=type_, approval_status=approval, q=q, page=page)
    return render_template(
        "admin/businesses_list.html",
        form=form,
        result=result,
        type=type_,
        approval=approval,
        q=q,
    )


@bp.post("/businesses/<int:user_id>/approve")
@login_required
@admin_required
def businesses_approve(user_id: int):
    form = UserActionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado.", "error")
        return redirect(url_for("admin.businesses_pending"))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    profile = user.workshop_profile or user.store_profile
    if not profile:
        flash("Este usuario no tiene perfil de negocio.", "error")
        return redirect(url_for("admin.businesses_pending"))
    if profile.approval_status == ApprovalStatus.APPROVED:
        flash("Ya estaba aprobado.", "info")
        return redirect(url_for("admin.businesses_pending"))
    try:
        approve_account(target_user=user, by_admin_id=current_user.id)
    except SQLAlchemyError:
        db.session.rollback()
        flash("No pudimos aprobar la cuenta. Intentá de nuevo.", "error")
        return redirect(url_for("admin.businesses_pending"))
    flash(f"Cuenta de {user.email} aprobada.", "success")
    return redirect(url_for("admin.businesses_pending"))


@bp.post("/businesses/<int:user_id>/reject")
@login_required
@admin_required
def businesses_reject(user_id: int):
    form = RejectBusinessForm()
    if not form.validate_on_submit():
        flash("El motivo debe tener al menos 10 caracteres.", "error")
        return redirect(url_for("admin.businesses_pending"))
    user = db.session.get(User, user_id)
    if not user:
        abort(404)
    profile = user.workshop_profile or user.store_profile
    if not profile:
        flash("Este usuario no tiene perfil de negocio.", "error")
        return redirect(url_for("admin.businesses_pending"))
    try:
        reject_account(
            target_user=user,
            by_admin_id=current_user.id,
            reason=form.reason.data or "",
        )
    except SQLAlchemyError:
        db.session.rollback()
        flash("No pudimos rechazar la cuenta. Intentá de nuevo.", "error")
        return redirect(url_for("admin.businesses_pending"))
    flash(f"Cuenta de {user.email} rechazada.", "success")
    return redirect(url_for("admin.businesses_pending"))


# ---------------------------------------------------------------------------
# Transactions (mostly SIMULATED-* in PMV)
# ---------------------------------------------------------------------------


@bp.get("/transactions")
@login_required
@admin_required
def transactions_list():
    form = TransactionFilterForm(request.args)
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    status = (request.args.get("status") or "").strip() or None
    from_date = (request.args.get("from_date") or "").strip() or None
    to_date = (request.args.get("to_date") or "").strip() or None
    result, totals = list_transactions(
        status=status, from_date=from_date, to_date=to_date, page=page
    )
    return render_template(
        "admin/transactions.html",
        form=form,
        result=result,
        totals=totals,
        status=status,
        from_date=from_date,
        to_date=to_date,
    )


# ---------------------------------------------------------------------------
# Parts moderation
# ---------------------------------------------------------------------------


@bp.get("/parts")
@login_required
@admin_required
def parts_list():
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    q = (request.args.get("q") or "").strip() or None
    only_inactive = (request.args.get("only_inactive") or "") == "1"
    result = list_parts(q=q, only_inactive=only_inactive, page=page)
    action_form = UserActionForm()  # generic CSRF carrier
    return render_template(
        "admin/parts_list.html",
        result=result,
        q=q,
        only_inactive=only_inactive,
        action_form=action_form,
    )


@bp.route("/parts/<int:part_id>/edit", methods=["GET", "POST"])
@login_required
@admin_required
def parts_edit(part_id: int):
    part = db.session.get(Part, part_id)
    if not part:
        abort(404)
    form = EditPartForm(obj=part)
    if form.validate_on_submit():
        part.nombre = form.nombre.data.strip()
        part.marca = (form.marca.data or "").strip() or None
        part.modelo_compatible = (form.modelo_compatible.data or "").strip() or None
        part.sku = (form.sku.data or "").strip() or None
        part.precio = form.precio.data
        part.stock = form.stock.data
        part.active = bool(form.active.data)
        part.descripcion = (form.descripcion.data or "").strip() or None
        db.session.commit()
        audit("admin.part_edited", actor_id=current_user.id, target_id=part.id)
        flash("Repuesto actualizado.", "success")
        return redirect(url_for("admin.parts_list"))
    return render_template("admin/parts_edit.html", form=form, part=part)


@bp.post("/parts/<int:part_id>/toggle")
@login_required
@admin_required
def parts_toggle(part_id: int):
    form = UserActionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado.", "error")
        return redirect(url_for("admin.parts_list"))
    part = db.session.get(Part, part_id)
    if not part:
        abort(404)
    part.active = not part.active
    db.session.commit()
    audit(
        "admin.part_toggled",
        actor_id=current_user.id,
        target_id=part.id,
        active=part.active,
    )
    flash(
        f"Repuesto {'visible' if part.active else 'oculto'} en el catálogo.", "success"
    )
    return redirect(url_for("admin.parts_list"))


@bp.post("/parts/<int:part_id>/delete")
@login_required
@admin_required
def parts_delete(part_id: int):
    form = UserActionForm()
    if not form.validate_on_submit():
        flash("Formulario expirado.", "error")
        return redirect(url_for("admin.parts_list"))
    part = db.session.get(Part, part_id)
    if not part:
        abort(404)
    db.session.delete(part)
    db.session.commit()
    audit("admin.part_deleted", actor_id=current_user.id, target_id=part_id)
    flash("Repuesto eliminado.", "success")
    return redirect(url_for("admin.parts_list"))


# ---------------------------------------------------------------------------
# Audit log + email log
# ---------------------------------------------------------------------------


@bp.get("/audit-log")
@login_required
@admin_required
def audit_log():
    event_filter = (request.args.get("event") or "").strip() or None
    events = read_audit_log(limit=500, event_filter=event_filter)
    event_types = list_audit_event_types()
    return render_template(
        "admin/audit_log.html",
        events=events,
        event_types=event_types,
        event_filter=event_filter,
    )


@bp.get("/email-log")
@login_required
@admin_required
def email_log():
    page = max(1, request.args.get("page", default=1, type=int) or 1)
    status = (request.args.get("status") or "").strip() or None
    result = list_email_log(status=status, page=page)
    return render_template("admin/email_log.html", result=result, status=status)
