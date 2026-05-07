from flask import Blueprint

bp = Blueprint("vehicles", __name__, template_folder="templates")

from app.blueprints.vehicles import routes  # noqa: E402, F401
