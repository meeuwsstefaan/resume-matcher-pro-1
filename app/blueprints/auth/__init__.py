from flask import Blueprint

# Blueprints (feature modules / API surface or endpoints)
#
# Blueprints are a way to organize your application into discrete features.
# They allow you to keep your code organized and keep your routes separate from your views.
#
# Each feature area (auth, matching, poster, freelancer) is a blueprint.
#
# Blueprints are registered in create_app() like:
# app.register_blueprint(auth_bp, url_prefix="/api/auth")
#
# See https://flask.palletsprojects.com/en/1.1.x/blueprints/
#
# A directory roughly corresponds to an "API module" or business domain area.


bp = Blueprint("auth", __name__)

from . import routes  # noqa: E402,F401
