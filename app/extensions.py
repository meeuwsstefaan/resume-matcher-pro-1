from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO

# Shared infrastructure objects
#
# These are created once when the application starts (unbound)
# then bound to the app inside create_app() via *.init_app(app).
#
# This avoid circular imports and keeps infrastructure centralized.

db = SQLAlchemy()
migrate = Migrate()
jwt = JWTManager()
socketio = SocketIO(async_mode="threading", cors_allowed_origins=[])