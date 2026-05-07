import os
from pathlib import Path

from flask import Flask
from sqlalchemy import event
from sqlalchemy.engine import Engine

from app.config import config_map
from app.extensions import csrf, db, limiter, login_manager, mail, migrate


@event.listens_for(Engine, "connect")
def _set_sqlite_pragma(dbapi_connection, connection_record):
    cls_name = dbapi_connection.__class__.__module__
    if "sqlite" not in cls_name.lower():
        return
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


def create_app(config_name: str = "dev") -> Flask:
    app = Flask(
        __name__,
        instance_relative_config=True,
        static_folder="static",
        template_folder="templates",
    )

    app.url_map.strict_slashes = False

    cfg_cls = config_map.get(config_name, config_map["dev"])
    app.config.from_object(cfg_cls)

    if app.config.get("BEHIND_PROXY"):
        from werkzeug.middleware.proxy_fix import ProxyFix

        app.wsgi_app = ProxyFix(
            app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1
        )

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.instance_path, "uploads").mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    migrate.init_app(app, db, render_as_batch=True)
    login_manager.init_app(app)
    mail.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    from app import models  # noqa: F401  — ensure models are registered with SQLAlchemy

    _register_blueprints(app)
    _register_error_handlers(app)
    _register_context_processors(app)
    _register_template_filters(app)

    from app.cli import register_cli

    register_cli(app)

    @app.route("/healthz")
    def _healthz():
        return {"status": "ok"}, 200

    return app


def _register_blueprints(app: Flask) -> None:
    from app.blueprints.admin import bp as admin_bp
    from app.blueprints.auth import bp as auth_bp
    from app.blueprints.checkout import bp as checkout_bp
    from app.blueprints.core import bp as core_bp
    from app.blueprints.media import bp as media_bp
    from app.blueprints.notifications import bp as notif_bp
    from app.blueprints.parts import bp as parts_bp
    from app.blueprints.quotes import bp as quotes_bp
    from app.blueprints.tracking import bp as tracking_bp
    from app.blueprints.vehicles import bp as vehicles_bp
    from app.blueprints.workshops import bp as workshops_bp

    app.register_blueprint(core_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(vehicles_bp, url_prefix="/vehicles")
    app.register_blueprint(workshops_bp)
    app.register_blueprint(quotes_bp)
    app.register_blueprint(parts_bp)
    app.register_blueprint(checkout_bp, url_prefix="/checkout")
    app.register_blueprint(tracking_bp)
    app.register_blueprint(notif_bp, url_prefix="/notifications")
    app.register_blueprint(admin_bp, url_prefix="/admin")
    app.register_blueprint(media_bp)


def _register_error_handlers(app: Flask) -> None:
    from flask import flash, redirect, render_template, request

    @app.errorhandler(400)
    def _400(e):
        return render_template("errors/400.html"), 400

    @app.errorhandler(401)
    def _401(e):
        return render_template("errors/401.html"), 401

    @app.errorhandler(403)
    def _403(e):
        # If the user is logged in, send them to their own panel instead of the
        # generic 403 page. Recovers smoothly from stale cookies, cached URLs,
        # or links shared between roles. Anonymous users still see the page.
        from flask_login import current_user

        if current_user.is_authenticated:
            from app.utils.decorators import home_for_role

            flash("Esa sección no es para tu cuenta. Te llevamos a tu panel.", "info")
            return redirect(home_for_role(current_user))
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def _404(e):
        return render_template("errors/404.html"), 404

    @app.errorhandler(413)
    def _413(e):
        """Defense in depth — Werkzeug raises 413 before our forms see it."""
        max_mb = app.config.get("UPLOAD_MAX_MB", 5)
        flash(
            f"El archivo supera el tamaño máximo permitido ({max_mb} MB). "
            "Reducí el tamaño y volvé a intentar.",
            "error",
        )
        target = request.referrer or "/"
        return redirect(target), 413

    @app.errorhandler(500)
    def _500(e):
        return render_template("errors/500.html"), 500


def _register_context_processors(app: Flask) -> None:
    import time
    asset_version = str(int(time.time()))

    @app.context_processor
    def _inject_globals():
        return {
            "BRAND_NAME": "AutoBit",
            "BRAND_RED": "#8E1F2A",
            "CURRENCY_SYMBOL": app.config.get("CURRENCY_SYMBOL", "S/"),
            "CURRENCY_CODE": app.config.get("CURRENCY_CODE", "PEN"),
            "ASSET_VERSION": asset_version,
        }

    @app.context_processor
    def _inject_admin_badges():
        """Sidebar badge — count of pending taller/tienda awaiting approval.

        Only computed for authenticated admins; non-admin templates get the
        key set to 0 so ``{% if pending_businesses_count %}`` short-circuits.
        Cheap query (count of WorkshopProfile + StoreProfile in pending state).
        """
        from flask_login import current_user

        try:
            is_admin = (
                current_user.is_authenticated
                and current_user.role
                and getattr(current_user.role, "value", str(current_user.role)) == "admin"
            )
        except Exception:
            is_admin = False
        if not is_admin:
            return {"pending_businesses_count": 0}

        from sqlalchemy import func, select

        from app.extensions import db
        from app.models import ApprovalStatus, StoreProfile, User, UserStatus, WorkshopProfile

        try:
            wp = db.session.execute(
                select(func.count())
                .select_from(WorkshopProfile)
                .join(User, User.id == WorkshopProfile.user_id)
                .where(
                    WorkshopProfile.approval_status == ApprovalStatus.PENDING,
                    User.status == UserStatus.PENDING,
                )
            ).scalar_one() or 0
            sp = db.session.execute(
                select(func.count())
                .select_from(StoreProfile)
                .join(User, User.id == StoreProfile.user_id)
                .where(
                    StoreProfile.approval_status == ApprovalStatus.PENDING,
                    User.status == UserStatus.PENDING,
                )
            ).scalar_one() or 0
        except Exception:
            wp, sp = 0, 0
        return {"pending_businesses_count": int(wp) + int(sp)}


def _register_template_filters(app: Flask) -> None:
    @app.template_filter("currency_pen")
    def currency_pen(value) -> str:
        """Render a numeric value as Peruvian sol amount: ``S/ 1,234.56``."""
        if value is None:
            return "S/ 0.00"
        try:
            amount = float(value)
        except (TypeError, ValueError):
            return "S/ 0.00"
        return f"S/ {amount:,.2f}"
