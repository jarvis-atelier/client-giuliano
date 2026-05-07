from flask import redirect, render_template
from flask_login import current_user

from app.blueprints.core import bp
from app.utils.decorators import home_for_role


@bp.get("/")
def index():
    if current_user.is_authenticated and current_user.role:
        role = getattr(current_user.role, "value", str(current_user.role))
        if role in ("admin", "taller", "tienda"):
            return redirect(home_for_role(current_user))
    return render_template("core/index.html")


@bp.get("/faq")
def faq():
    return render_template("core/faq.html")


@bp.get("/partners")
def partners():
    return render_template("core/partners.html")


@bp.get("/legales/terminos")
def terminos():
    return render_template("core/legales.html", section="terminos")


@bp.get("/legales/privacidad")
def privacidad():
    return render_template("core/legales.html", section="privacidad")
