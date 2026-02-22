from flask import jsonify, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
    set_access_cookies,
    unset_jwt_cookies,
)

from app.extensions import db
from app.models.user import User, UserRole
from . import bp


@bp.post("/register")
def register():
    payload = request.get_json(force=True)

    role = payload.get("role")
    email = payload.get("email")
    password = payload.get("password")

    if role not in {r.value for r in UserRole}:
        return jsonify({"error": "invalid_role"}), 400
    if not email or not password:
        return jsonify({"error": "email_and_password_required"}), 400

    if User.query.filter_by(email=email).first():
        return jsonify({"error": "email_already_used"}), 409

    user = User(email=email, role=UserRole(role))
    user.set_password(password)

    db.session.add(user)
    db.session.commit()

    return jsonify({"id": user.id, "email": user.email, "role": user.role.value}), 201


# Sets the access cookie
@bp.post("/login")
def login():
    payload = request.get_json(force=True)
    email = payload.get("email")
    password = payload.get("password")

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "invalid_credentials"}), 401

    token = create_access_token(identity=str(user.id), additional_claims={"role": user.role.value})

    resp = jsonify({"logged_in": True, "user": {"id": user.id, "email": user.email, "role": user.role.value}})
    set_access_cookies(resp, token)
    return resp


# clears cookies
@bp.post("/logout")
def logout():
    resp = jsonify({"logged_out": True})
    unset_jwt_cookies(resp)
    return resp


# lets the UI determine which dashboard/report to show
@bp.get("/me")
@jwt_required()
def me():
    user_id = int(get_jwt_identity())
    user = User.query.get_or_404(user_id)
    claims = get_jwt() or {}
    return jsonify(
        {
            "user": {
                "id": user.id,
                "email": user.email,
                "role": user.role.value,
            },
            "claims": {
                "role": claims.get("role"),
            },
        }
    )
