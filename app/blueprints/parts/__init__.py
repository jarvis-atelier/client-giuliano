from flask import Blueprint

bp = Blueprint("parts", __name__, template_folder="templates")

from app.blueprints.parts import routes  # noqa: E402, F401
