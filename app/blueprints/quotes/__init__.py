from flask import Blueprint

bp = Blueprint("quotes", __name__, template_folder="templates")

from app.blueprints.quotes import routes  # noqa: E402, F401
