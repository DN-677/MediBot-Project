from functools import wraps
from uuid import UUID

from flask import g, jsonify, session

from ..extensions import db
from ..models import User

ROLE_PERMISSIONS = {
    "administrator": frozenset(
        {
            "dashboard:read",
            "users:manage",
            "patients:read",
            "patients:write",
            "medicines:read",
            "medicines:write",
            "medication_plans:read",
            "medication_plans:write",
            "dose_schedules:read",
            "dose_schedules:write",
            "medication_events:read",
            "medication_events:write",
            "deliveries:read",
            "deliveries:write",
            "activity_logs:read",
        }
    ),
    "healthcare_worker": frozenset(
        {
            "dashboard:read",
            "patients:read",
            "patients:write",
            "medicines:read",
            "medicines:write",
            "medication_plans:read",
            "medication_plans:write",
            "dose_schedules:read",
            "dose_schedules:write",
            "medication_events:read",
            "medication_events:write",
            "deliveries:read",
            "deliveries:write",
            "activity_logs:read",
        }
    ),
    "viewer": frozenset(
        {
            "dashboard:read",
            "patients:read",
            "medicines:read",
            "medication_plans:read",
            "deliveries:read",
        }
    ),
}


def get_current_user():
    if getattr(g, "_current_user_loaded", False):
        return g._current_user

    g._current_user_loaded = True
    user_id = session.get("user_id")
    if not user_id:
        g._current_user = None
        return None

    try:
        parsed_user_id = UUID(user_id)
    except (TypeError, ValueError):
        session.clear()
        g._current_user = None
        return None

    user = db.session.get(User, parsed_user_id)
    if user is None or not user.is_active or not user.care_home.is_active:
        session.clear()
        g._current_user = None
        return None

    g._current_user = user
    return user


def permission_required(permission):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = get_current_user()
            if user is None:
                return jsonify({"error": "Authentication required."}), 401
            if permission not in ROLE_PERMISSIONS.get(user.role, frozenset()):
                return jsonify({"error": "Permission denied."}), 403
            return view(*args, **kwargs)

        return wrapped

    return decorator
