from flask import Blueprint

bp = Blueprint("freelancer", __name__)

from . import routes  # noqa: E402,F401