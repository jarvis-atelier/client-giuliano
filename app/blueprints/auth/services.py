from datetime import datetime, timezone
from typing import Optional

from flask import url_for
from passlib.hash import bcrypt
from sqlalchemy import func

from app.extensions import db
from app.models import (
    ApprovalStatus,
    Role,
    StoreProfile,
    User,
    UserStatus,
    WorkshopProfile,
)
from app.services import notifications as notif
from app.utils.audit import audit
from app.utils.tokens import make_token, read_token

RESET_TOKEN_SALT = "auth.reset"
RESET_TOKEN_TTL_SECONDS = 60 * 60  # 1 hour


def _bcrypt_hash(password: str) -> str:
    return bcrypt.using(rounds=12).hash(password)


def verify_password(user: User, password: str) -> bool:
    if not user or not user.password_hash:
        return False
    try:
        return bcrypt.verify(password, user.password_hash)
    except (ValueError, TypeError):
        return False


def find_user_by_email(email: str) -> Optional[User]:
    if not email:
        return None
    return db.session.execute(
        db.select(User).where(func.lower(User.email) == email.strip().lower())
    ).scalar_one_or_none()


def register_user(*, email: str, password: str, role: str) -> User:
    """Create a User + matching profile when applicable.

    - role=usuario  -> status=active (per spec the verification flow is RF-AUTH-03 but
      Lote 2 keeps direct activation; verification email will be wired in Lote 7).
    - role=taller   -> status=pending, WorkshopProfile(approval_status=pending), is_active blocked at login
    - role=tienda   -> status=pending, StoreProfile(approval_status=pending), is_active blocked at login
    """
    role_norm = (role or "").strip().lower()
    if role_norm not in {Role.USUARIO.value, Role.TALLER.value, Role.TIENDA.value}:
        raise ValueError(f"role inválido: {role!r}")

    user = User(
        email=email.strip().lower(),
        password_hash=_bcrypt_hash(password),
        role=Role(role_norm),
        status=UserStatus.ACTIVE if role_norm == Role.USUARIO.value else UserStatus.PENDING,
        email_verified=(role_norm == Role.USUARIO.value),
    )
    db.session.add(user)
    db.session.flush()

    if role_norm == Role.TALLER.value:
        db.session.add(WorkshopProfile(user_id=user.id, approval_status=ApprovalStatus.PENDING))
    elif role_norm == Role.TIENDA.value:
        db.session.add(StoreProfile(user_id=user.id, approval_status=ApprovalStatus.PENDING))

    db.session.commit()

    audit("auth.register", actor_id=user.id, role=role_norm, status=user.status.value)

    # Welcome / pending-review notification (best-effort).
    try:
        if role_norm == Role.USUARIO.value:
            notif.notify_user_registered(user)
        else:
            notif.notify_business_pending_review(user)
    except Exception:
        # Notifications never break registration.
        pass

    return user


def generate_reset_token(user: User) -> str:
    return make_token({"uid": user.id, "h": user.password_hash[-12:]}, salt=RESET_TOKEN_SALT)


def consume_reset_token(token: str) -> Optional[User]:
    payload = read_token(token, salt=RESET_TOKEN_SALT, max_age_seconds=RESET_TOKEN_TTL_SECONDS)
    if not isinstance(payload, dict):
        return None
    uid = payload.get("uid")
    fingerprint = payload.get("h")
    if not isinstance(uid, int):
        return None
    user = db.session.get(User, uid)
    if not user:
        return None
    # Single-use: token is bound to the current password_hash tail; once changed, old tokens fail.
    if (user.password_hash or "")[-12:] != fingerprint:
        return None
    return user


def apply_password_reset(user: User, new_password: str) -> None:
    user.password_hash = _bcrypt_hash(new_password)
    db.session.commit()
    audit("auth.password_reset_success", actor_id=user.id)


def send_reset_email(user: User) -> None:
    token = generate_reset_token(user)
    reset_url = url_for("auth.reset", token=token, _external=True)
    notif.notify_password_reset_requested(
        user, reset_url, ttl_minutes=RESET_TOKEN_TTL_SECONDS // 60
    )
    audit("auth.password_reset_request", actor_id=user.id)


def send_pending_review_email(user: User) -> None:
    """Compat shim — delegates to the central notification service."""
    notif.notify_business_pending_review(user)


def approve_account(*, target_user: User, by_admin_id: int) -> None:
    """Approve a taller/tienda. Sets profile.approval_status=approved + user.status=active."""
    profile = target_user.workshop_profile or target_user.store_profile
    if not profile:
        raise ValueError("Usuario sin perfil de negocio.")
    profile.approval_status = ApprovalStatus.APPROVED
    profile.approved_by = by_admin_id
    profile.approved_at = datetime.now(timezone.utc)
    profile.reject_reason = None
    target_user.status = UserStatus.ACTIVE
    db.session.commit()
    audit("auth.account_approved", actor_id=by_admin_id, target_id=target_user.id)
    notif.notify_business_approved(target_user)


def reject_account(*, target_user: User, by_admin_id: int, reason: str) -> None:
    profile = target_user.workshop_profile or target_user.store_profile
    if not profile:
        raise ValueError("Usuario sin perfil de negocio.")
    reason_clean = (reason or "").strip()[:500]
    profile.approval_status = ApprovalStatus.REJECTED
    profile.reject_reason = reason_clean
    profile.approved_by = by_admin_id
    profile.approved_at = datetime.now(timezone.utc)
    target_user.status = UserStatus.REJECTED
    db.session.commit()
    audit(
        "auth.account_rejected",
        actor_id=by_admin_id,
        target_id=target_user.id,
        reason=reason_clean,
    )
    notif.notify_business_rejected(target_user, reason_clean)
