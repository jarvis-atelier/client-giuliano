import click
from flask import Flask
from flask.cli import AppGroup

from app.blueprints.auth.services import approve_account, find_user_by_email
from app.extensions import db
from app.models import Role, User, UserStatus

from app.seed import run_seed


cli_group = AppGroup("cli", help="Operational helpers (approval, seed, jobs).")


@cli_group.command("approve-account")
@click.argument("email")
def approve_account_cmd(email: str) -> None:
    """Approve a pending taller/tienda account by email — admin override for dev/test."""
    user = find_user_by_email(email)
    if not user:
        raise click.ClickException(f"No existe un usuario con email {email!r}.")
    if user.role not in (Role.TALLER, Role.TIENDA):
        raise click.ClickException(f"El usuario {email} es {user.role.value}, no es un negocio.")

    admin = db.session.execute(
        db.select(User).where(User.role == Role.ADMIN).order_by(User.id.asc()).limit(1)
    ).scalar_one_or_none()
    admin_id = admin.id if admin else user.id  # fallback for fresh dev DBs without admin

    approve_account(target_user=user, by_admin_id=admin_id)
    click.echo(f"OK — {email} aprobado, status={user.status.value}.")


@cli_group.command("expire-quotes")
def expire_quotes_cmd() -> None:
    """Auto-close expired QuoteRequests (run daily via cron / Task Scheduler)."""
    from app.blueprints.quotes.services import expire_open_quote_requests

    n = expire_open_quote_requests()
    click.echo(f"OK — {n} solicitud(es) marcada(s) como cerrada_por_expiracion.")


@cli_group.command("release-stale-reservations")
def release_stale_reservations_cmd() -> None:
    """Release expired stock reservations (run every 1-5 min via cron / Task Scheduler).

    Stale = ``status=active AND expires_at < now``. Marks the reservation
    RELEASED and removes the corresponding OrderItem when the parent Order is
    still in ``creada`` (i.e., user never paid). Idempotent.
    """
    from app.blueprints.parts.services import release_stale_reservations

    n = release_stale_reservations()
    click.echo(f"OK — {n} reserva(s) de stock liberada(s).")


@cli_group.command("purge-email-log")
@click.option("--days", default=180, type=int, help="Retention window in days (default: 180).")
def purge_email_log_cmd(days: int) -> None:
    """Delete NotificationLog rows older than ``--days`` days. Idempotent."""
    from app.services.notifications import purge_email_log

    n = purge_email_log(days=days)
    click.echo(f"OK — {n} fila(s) de NotificationLog eliminadas (>{days} días).")


@cli_group.command("rotate-audit-log")
def rotate_audit_log_cmd() -> None:
    """Snapshot ``instance/audit.log`` to ``audit-<timestamp>.log``. Idempotent.

    Useful when the size-based threshold hasn't tripped yet but you want a
    clean log file for a release boundary.
    """
    from app.utils.audit import rotate_audit_log_now

    rotated = rotate_audit_log_now()
    if rotated:
        click.echo("OK — audit.log rotado.")
    else:
        click.echo("OK — audit.log no existe o está vacío, nada que rotar.")


@cli_group.command("create-admin")
@click.argument("email")
@click.argument("password")
def create_admin_cmd(email: str, password: str) -> None:
    """Create a fresh admin account (role=admin, status=active)."""
    from passlib.hash import bcrypt

    if find_user_by_email(email):
        raise click.ClickException(f"Ya existe un usuario con email {email!r}.")
    user = User(
        email=email.strip().lower(),
        password_hash=bcrypt.using(rounds=12).hash(password),
        role=Role.ADMIN,
        status=UserStatus.ACTIVE,
        email_verified=True,
    )
    db.session.add(user)
    db.session.commit()
    click.echo(f"OK — admin creado: {email}.")


@click.command("seed")
@click.option("--reset", is_flag=True, help="Drop & recreate all tables, reapply migrations, then seed.")
@click.option("--demo", is_flag=True, help="Also generate sample QuoteRequests + responses + a paid Order for an investor demo.")
def seed_cmd(reset: bool, demo: bool) -> None:
    """Seed the database from ``seeds/*.json`` (idempotent).

    Defaults: load admin + 5 usuarios + 20 talleres + 50 parts + service catalog.
    With --demo: also create 5 sample quote requests with multi-taller responses
    and one paid+finalized Order so the investor demo state is rich.
    """
    counts = run_seed(reset=reset, demo=demo)
    click.echo("OK — seed aplicado:")
    for k, v in counts.items():
        click.echo(f"  - {k}: {v}")


def register_cli(app: Flask) -> None:
    app.cli.add_command(cli_group)
    app.cli.add_command(seed_cmd)
