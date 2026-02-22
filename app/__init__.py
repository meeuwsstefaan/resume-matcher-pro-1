import os
from pathlib import Path

from flask import Flask, jsonify

from .config import Config
from .extensions import db, jwt, migrate, socketio


# This file wires everything together. It's the "composition root".


def _load_dotenv_if_present() -> None:
    """
    Load environment variables from a local .env file (if present) without extra dependencies.

    This is intentionally small and strict:
    - ignores blank lines and comments
    - supports KEY=VALUE (splits on first '=')
    - strips surrounding single/double quotes
    - does NOT overwrite variables already set in the OS environment
    """
    # Project root assumed to be the parent of the "app" package directory
    project_root_env = Path(__file__).resolve().parent.parent / ".env"
    cwd_env = Path.cwd() / ".env"

    env_path = project_root_env if project_root_env.exists() else cwd_env
    if not env_path.exists():
        return

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue

        # Support: export KEY=VALUE
        if line.startswith("export "):
            line = line[len("export "):].strip()

        if "=" not in line:
            # Malformed line, ignore safely.
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')

        if key and key not in os.environ:
            os.environ[key] = value


# app factory
# loads env/config
# initializes DB/JWT/migrations/socketio
# registers HTTP routes (blueprints)
# registers websocket event handlers
def create_app(config_object=Config) -> Flask:
    _load_dotenv_if_present()

    app = Flask(__name__)
    app.config.from_object(config_object)

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        raise RuntimeError(
            "Database URL is not configured. Set either SQLALCHEMY_DATABASE_URI or DATABASE_URL environment variable "
            "in your environment or in a .env file at the project root. "
            "Example: DATABASE_URL=postgresql+psycopg://user.pass@localhost:5432/db_name"
        )

    _ensure_dirs(app)

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)

    # Initialize Socket.IO with the Flask app (required before socketio.run / events)
    socketio.init_app(
        app,
        cors_allowed_origins=app.config["CORS_ORIGINS"],
    )

    # Models import (ensures Alembic sees them)
    from . import models  # noqa: F401

    # Blueprints
    from .blueprints.auth import bp as auth_bp
    from .blueprints.freelancer import bp as freelancer_bp
    from .blueprints.poster import bp as poster_bp
    from .blueprints.matching import bp as matching_bp
    from .blueprints.web import bp as web_bp

    app.register_blueprint(web_bp)  # server-rendered UI
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(freelancer_bp, url_prefix="/api/freelancers")
    app.register_blueprint(poster_bp, url_prefix="/api/posters")
    app.register_blueprint(matching_bp, url_prefix="/api/matching")

    # Socket events
    from .blueprints.realtime.sockets import register_socket_handlers
    register_socket_handlers(socketio)

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    return app


def _ensure_dirs(app: Flask) -> None:
    os.makedirs(app.config["RESUME_UPLOAD_DIR"], exist_ok=True)
    os.makedirs(app.config["PARSED_RESUME_DIR"], exist_ok=True)
    os.makedirs(os.path.join(app.config["DATA_OUT_DIR"], "match_reports"), exist_ok=True)