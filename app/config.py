import os
from pathlib import Path


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret")
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-jwt-secret")

    # Prefer the standard Flask config name but keep DATABASE_URL for convenience.
    _db_url = os.getenv("SQLALCHEMY_DATABASE_URI") or os.getenv("DATABASE_URL")

    if not _db_url:
        # Stable default DB location (not dependent on the current working directory).
        project_root = Path(__file__).resolve().parents[1]
        instance_dir = project_root / "instance"
        instance_dir.mkdir(parents=True, exist_ok=True)
        _db_url = f"sqlite:///{(instance_dir / 'ai_space_explorer.db').as_posix()}"

    SQLALCHEMY_DATABASE_URI = _db_url
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DATA_IN_DIR = os.getenv("DATA_IN_DIR", "data/in")
    DATA_OUT_DIR = os.getenv("DATA_OUT_DIR", "data/out")

    RESUME_UPLOAD_DIR = os.path.join(DATA_IN_DIR, "resumes")
    PARSED_RESUME_DIR = os.path.join(DATA_OUT_DIR, "parsed_resumes")

    CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")]

    # --- JWT via HttpOnly cookies (web UI friendly, avoids localStorage tokens) ---
    JWT_TOKEN_LOCATION = ["cookies"]
    JWT_COOKIE_SECURE = os.getenv("JWT_COOKIE_SECURE", "0") == "1"  # set to 1 behind HTTPS
    JWT_COOKIE_SAMESITE = os.getenv("JWT_COOKIE_SAMESITE", "Lax")
    JWT_SESSION_COOKIE = True

    # CSRF protection for cookie-based JWT:
    # Flask-JWT-Extended will set a readable CSRF cookie; frontend must echo it in X-CSRF-TOKEN.
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_CSRF_IN_COOKIES = True
