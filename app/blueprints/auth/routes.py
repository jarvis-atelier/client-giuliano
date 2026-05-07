from datetime import datetime, timezone
from urllib.parse import urlparse

from flask import flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.blueprints.auth import bp
from app.blueprints.auth.forms import ForgotForm, LoginForm, RegisterForm, ResetForm
from app.blueprints.auth.services import (
    apply_password_reset,
    consume_reset_token,
    find_user_by_email,
    register_user,
    send_pending_review_email,
    send_reset_email,
    verify_password,
)
from app.extensions import db, limiter
from app.models import Role, User, UserStatus
from app.utils.audit import audit
from app.utils.decorators import home_for_role


def _safe_next(target: str | None) -> str | None:
    if not target:
        return None
    parsed = urlparse(target)
    # Only allow relative redirects (no scheme/netloc) to prevent open-redirect.
    if parsed.scheme or parsed.netloc:
        return None
    if not target.startswith("/"):
        return None
    return target


@bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("core.index"))

    form = RegisterForm()
    # Pre-select role from query string (?role=taller for partner-landing CTAs)
    if request.method == "GET":
        qrole = (request.args.get("role") or "").strip().lower()
        if qrole in {"usuario", "taller", "tienda"}:
            form.role_choice.data = qrole

    if form.validate_on_submit():
        if find_user_by_email(form.email.data):
            form.email.errors.append("Ese email ya está registrado.")
        else:
            user = register_user(
                email=form.email.data,
                password=form.password.data,
                role=form.role_choice.data,
            )
            if user.role == Role.USUARIO:
                login_user(user)
                user.last_login_at = datetime.now(timezone.utc)
                db.session.commit()
                flash("¡Bienvenido a AutoBit!", "success")
                return redirect(url_for("core.index"))
            # Business: pending review
            send_pending_review_email(user)
            flash("Tu cuenta fue creada y está en revisión.", "info")
            return redirect(url_for("auth.awaiting_approval", email=user.email))

    return render_template("auth/register.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("5 per 15 minutes", methods=["POST"], deduct_when=lambda r: r.status_code in (200, 401))
def login():
    if current_user.is_authenticated:
        return redirect(url_for("core.index"))

    form = LoginForm()
    if form.validate_on_submit():
        user = find_user_by_email(form.email.data)
        if not user or not verify_password(user, form.password.data):
            audit("auth.login_failed", email=(form.email.data or "").lower())
            flash("Email o contraseña incorrectos.", "error")
            return render_template("auth/login.html", form=form), 401

        if user.status == UserStatus.PENDING:
            audit("auth.login_blocked_pending", actor_id=user.id)
            flash("Tu cuenta está en revisión. Te avisaremos por email cuando se apruebe.", "info")
            return redirect(url_for("auth.awaiting_approval", email=user.email))

        if user.status == UserStatus.REJECTED:
            audit("auth.login_blocked_rejected", actor_id=user.id)
            flash("Tu cuenta fue rechazada. Contactá soporte para más información.", "error")
            return render_template("auth/login.html", form=form), 403

        if user.status == UserStatus.SUSPENDED:
            audit("auth.login_blocked_suspended", actor_id=user.id)
            flash("Tu cuenta fue suspendida.", "error")
            return render_template("auth/login.html", form=form), 403

        if user.status != UserStatus.ACTIVE:
            flash("Tu cuenta no está activa.", "error")
            return render_template("auth/login.html", form=form), 403

        login_user(user, remember=bool(form.remember.data))
        user.last_login_at = datetime.now(timezone.utc)
        db.session.commit()
        audit("auth.login_success", actor_id=user.id)

        nxt = _safe_next(request.args.get("next") or request.form.get("next"))
        return redirect(nxt or home_for_role(user))

    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    audit("auth.logout", actor_id=current_user.id)
    logout_user()
    flash("Sesión cerrada.", "info")
    return redirect(url_for("core.index"))


@bp.route("/forgot", methods=["GET", "POST"])
@limiter.limit("3 per hour", methods=["POST"])
def forgot():
    form = ForgotForm()
    if form.validate_on_submit():
        user = find_user_by_email(form.email.data)
        if user:
            send_reset_email(user)
        # Anti-enumeration: same response either way.
        flash("Si el email existe, te enviamos un enlace para restablecer la contraseña.", "info")
        return redirect(url_for("auth.login"))

    return render_template("auth/forgot.html", form=form)


@bp.route("/reset/<token>", methods=["GET", "POST"])
def reset(token: str):
    user = consume_reset_token(token)
    if not user:
        flash("El enlace es inválido o expiró. Solicitá uno nuevo.", "error")
        return redirect(url_for("auth.forgot"))

    form = ResetForm()
    if form.validate_on_submit():
        apply_password_reset(user, form.password.data)
        flash("Tu contraseña fue actualizada. Ingresá con tus nuevos datos.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/reset.html", form=form)


@bp.get("/awaiting-approval")
def awaiting_approval():
    email = request.args.get("email")
    if current_user.is_authenticated and current_user.status == UserStatus.ACTIVE:
        return redirect(url_for("core.index"))
    return render_template("auth/awaiting_approval.html", email=email)
