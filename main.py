import os
from datetime import datetime
from os import environ

from app import create_app
from app.extensions import socketio

# Main entry point
if __name__ == "__main__":
    print(f"T: {datetime.now().strftime("%m-%d-%Y")} @ {datetime.now().strftime("%H:%M:%S")}")

if os.getenv("APP_DEBUG").lower() == "true":
    print("AI Space Explorer running in APP_DEBUG mode")
    print("CWD: ", os.getcwd())
    print(f"__file__: {__file__}")
else:
    print("AI Space Explorer running in production mode")

app = create_app()  # to build the Flask app instance


# For convenience, we add a simple endpoint to check if the server is running.
@app.get("/")
def index():
    return {
        "message": "API is running",
        "health": "/api/health",
        "auth_register": "/api/auth/register (POST)",
        "auth_login": "/api/auth/login (POST)",
    }


# Starts the server
socketio.run(
    app,
    host="0.0.0.0",
    port=5000,
    debug=True,
    allow_unsafe_werkzeug=True,
)
