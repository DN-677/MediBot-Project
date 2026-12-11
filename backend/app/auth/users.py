import re

from flask import Blueprint, jsonify, request
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from ..models.user import USER_ROLES
from .permissions import get_current_user, permission_required
from .routes import _safe_user

users_blueprint = Blueprint("users", __name__)
_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_MIN_PASSWORD_LENGTH = 12


def _valid_name(value):
    return isinstance(value, str) and 1 <= len(value.strip()) <= 120


def _valid_email(value):
    return (
        isinstance(value, str)
        and len(value.strip()) <= 255
        and bool(_EMAIL_PATTERN.fullmatch(value.strip()))
    )


def _active_administrator_count(care_home_id):
    return db.session.scalar(
        select(func.count(User.id)).where(
            User.care_home_id == care_home_id,
            User.role == "administrator",
            User.is_active.is_(True),
        )
    )


@users_blueprint.get("")
@permission_required("users:manage")
def list_users():
    current_user = get_current_user()
    users = db.session.scalars(
        select(User)
        .where(User.care_home_id == current_user.care_home_id)
        .order_by(User.name, User.email)
    ).all()
    return jsonify({"users": [_safe_user(user) for user in users]}), 200


@users_blueprint.post("")
@permission_required("users:manage")
def create_user():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify({"error": "A JSON request body is required."}), 400
    if "care_home_id" in payload:
        return jsonify({"error": "Users must belong to your care home."}), 400

    name = payload.get("name")
    email = payload.get("email")
    password = payload.get("password")
    role = payload.get("role")
    if not _valid_name(name):
        return jsonify({"error": "Name must contain 1 to 120 characters."}), 400
    if not _valid_email(email):
        return jsonify({"error": "A valid email address is required."}), 400
    if role not in USER_ROLES:
        return jsonify({"error": "Invalid role."}), 400
    if (
        not isinstance(password, str)
        or not _MIN_PASSWORD_LENGTH <= len(password) <= 1024
    ):
        return jsonify({"error": "Password must contain 12 to 1024 characters."}), 400

    current_user = get_current_user()
    normalized_email = email.strip().casefold()
    if db.session.scalar(select(User.id).where(User.email == normalized_email)):
        return jsonify({"error": "A user with that email already exists."}), 409

    user = User(
        care_home_id=current_user.care_home_id,
        name=name,
        email=normalized_email,
        role=role,
    )
    user.set_password(password)
    db.session.add(user)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "A user with that email already exists."}), 409

    return jsonify({"user": _safe_user(user)}), 201


@users_blueprint.patch("/<uuid:user_id>/role")
@permission_required("users:manage")
def change_user_role(user_id):
    payload = request.get_json(silent=True)
    role = payload.get("role") if isinstance(payload, dict) else None
    if role not in USER_ROLES:
        return jsonify({"error": "Invalid role."}), 400

    current_user = get_current_user()
    user = db.session.scalar(
        select(User).where(
            User.id == user_id,
            User.care_home_id == current_user.care_home_id,
        )
    )
    if user is None:
        return jsonify({"error": "User not found."}), 404
    if (
        user.is_active
        and user.role == "administrator"
        and role != "administrator"
        and _active_administrator_count(user.care_home_id) <= 1
    ):
        return jsonify({"error": "The last active administrator cannot be demoted."}), 409

    user.role = role
    db.session.commit()
    return jsonify({"user": _safe_user(user)}), 200


@users_blueprint.post("/<uuid:user_id>/deactivate")
@permission_required("users:manage")
def deactivate_user(user_id):
    current_user = get_current_user()
    if user_id == current_user.id:
        return jsonify({"error": "You cannot deactivate your own account."}), 409

    user = db.session.scalar(
        select(User).where(
            User.id == user_id,
            User.care_home_id == current_user.care_home_id,
        )
    )
    if user is None:
        return jsonify({"error": "User not found."}), 404
    if not user.is_active:
        return jsonify({"error": "User is already inactive."}), 409
    if (
        user.role == "administrator"
        and _active_administrator_count(user.care_home_id) <= 1
    ):
        return jsonify({"error": "The last active administrator cannot be deactivated."}), 409

    user.is_active = False
    db.session.commit()
    return jsonify({"user": _safe_user(user)}), 200
