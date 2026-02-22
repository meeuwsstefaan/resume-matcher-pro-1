# app/blueprints/web/routes.py
from flask import render_template

from . import bp


# This suggests you also have a server-rendered web UI component (classic Flask):
# - routes that return HTML templates (not JSON)
# - pages rendered from Jinja2 templates in app/templates/
#
# Tech involved: Flask + Jinja2 + static assets.


@bp.get("/")
def index():
    return render_template("index.html")


@bp.get("/register")
def register_page():
    return render_template("register.html")


@bp.get("/login")
def login_page():
    return render_template("login.html")


@bp.get("/dashboard")
def dashboard():
    return render_template("dashboard.html")