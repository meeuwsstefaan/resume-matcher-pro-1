from flask import Blueprint

bp = Blueprint("poster", __name__)

from . import routes  # noqa: E402,F401