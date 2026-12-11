import hashlib
import hmac

from flask import Blueprint, current_app, jsonify, request, session
from flask_wtf.csrf import generate_csrf
from sqlalchemy import select
from werkzeug.security import check_password_hash

from ..extensions import db, limiter
from ..models import User
from .permissions import get_current_user

auth_blueprint = Blueprint("auth", __name__)


def _normalized_email(value):
    return value.strip().casefold() if isinstance(value, str) else ""


def _login_email_key():
    payload = request.get_json(silent=True)
    email = _normalized_email(payload.get("email")) if isinstance(payload, dict) else ""
    digest = hmac.new(
        current_app.config["SECRET_KEY"].encode("utf-8"),
        email.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return f"login-email:{digest}"


def _safe_user(user):
    return {
        "id": str(user.id),
        "name": user.name,
        "email": user.email,
        "role": user.role,
        "is_active": user.is_active,
        "care_home": {
            "id": str(user.care_home.id),
            "name": user.care_home.name,
        },
    }


@auth_blueprint.get("/csrf")
def csrf_token():
    response = jsonify({"csrf_token": generate_csrf()})
    response.headers["Cache-Control"] = "no-store"
    return response


@auth_blueprint.post("/login")
@limiter.limit("5 per minute", key_func=_login_email_key)
def login():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "Email and password are required."}), 400

    email = _normalized_email(payload.get("email"))
    password = payload.get("password")
    if (
        not email
        or len(email) > 255
        or not isinstance(password, str)
        or not password
        or len(password) > 1024
    ):
        return jsonify({"error": "Email and password are required."}), 400

    user = db.session.scalar(select(User).where(User.email == email))
    password_valid = (
        user.check_password(password)
        if user is not None
        else check_password_hash(current_app.config["DUMMY_PASSWORD_HASH"], password)
    )
    if (
        not password_valid
        or user is None
        or not user.is_active
        or not user.care_home.is_active
    ):
        return jsonify({"error": "Invalid email or password."}), 401

    session.clear()
    session.permanent = True
    session["user_id"] = str(user.id)
    return jsonify({"user": _safe_user(user)}), 200


@auth_blueprint.post("/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out."}), 200


@auth_blueprint.get("/me")
def current_user_profile():
    user = get_current_user()
    if user is None:
        return jsonify({"error": "Authentication required."}), 401
    return jsonify({"user": _safe_user(user)}), 200
