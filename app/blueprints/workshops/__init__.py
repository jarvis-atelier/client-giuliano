from flask import Blueprint

bp = Blueprint("workshops", __name__, template_folder="templates")

from app.blueprints.workshops import routes  # noqa: E402, F401
