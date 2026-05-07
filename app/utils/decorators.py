from functools import wraps

from flask import abort, flash, redirect, request, url_for
from flask_login import current_user

from app.models.enums import ApprovalStatus, Role


def home_for_role(user) -> str:
    """Default landing per role — used after login and to recover from 403."""
    role = getattr(user.role, "value", str(user.role)) if user and user.role else None
    if role == Role.ADMIN.value:
        return url_for("admin.index")
    if role == Role.TALLER.value:
        return url_for("workshops.me")
    if role == Role.TIENDA.value:
        return url_for("parts.dashboard_listings")
    return url_for("core.index")


def _require_login_redirect():
    flash("Iniciá sesión para continuar.", "info")
    return redirect(url_for("auth.login", next=request.full_path if request.query_string else request.path))


def role_required(*roles: str):
    """Restrict access to users whose role matches one of the given role values.

    Admin always passes — admins can view any role-scoped page for moderation /
    auditing, no matter what role(s) the route was originally meant for.
    """
    valid = {r.value if hasattr(r, "value") else str(r) for r in roles}

    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return _require_login_redirect()
            user_role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
            if user_role == Role.ADMIN.value:
                return view(*args, **kwargs)
            if user_role not in valid:
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def admin_required(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return _require_login_redirect()
        user_role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
        if user_role != Role.ADMIN.value:
            abort(403)
        return view(*args, **kwargs)

    return wrapper


def approved_required(view):
    """Require an approved workshop or store profile (active business account)."""

    @wraps(view)
    def wrapper(*args, **kwargs):
        if not current_user.is_authenticated:
            return _require_login_redirect()
        role = current_user.role.value if hasattr(current_user.role, "value") else str(current_user.role)
        if role == Role.TALLER.value:
            profile = current_user.workshop_profile
        elif role == Role.TIENDA.value:
            profile = current_user.store_profile
        else:
            abort(403)
        if not profile or profile.approval_status != ApprovalStatus.APPROVED:
            return redirect(url_for("auth.awaiting_approval"))
        return view(*args, **kwargs)

    return wrapper
