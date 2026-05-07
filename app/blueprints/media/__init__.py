from flask import Blueprint

bp = Blueprint("media", __name__, url_prefix="/media")

from app.blueprints.media import routes  # noqa: E402, F401
