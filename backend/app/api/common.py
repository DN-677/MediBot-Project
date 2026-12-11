from datetime import datetime, timezone
from uuid import UUID

from flask import jsonify, request
from sqlalchemy import select

from ..extensions import db


def error_response(message, status):
    return jsonify({"error": message}), status


def read_json_payload(allowed_fields, required_fields=()):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return None, error_response("A JSON request body is required.", 400)
    if "care_home_id" in payload:
        return None, error_response("care_home_id must not be supplied.", 400)

    unexpected = set(payload) - set(allowed_fields)
    if unexpected:
        field = sorted(unexpected)[0]
        return None, error_response(f"Unexpected field: {field}.", 400)

    missing = set(required_fields) - set(payload)
    if missing:
        field = sorted(missing)[0]
        return None, error_response(f"{field} is required.", 400)
    return payload, None


def validate_text_fields(payload, field_lengths, required_fields=()):
    values = {}
    required_fields = set(required_fields)
    for field, max_length in field_lengths.items():
        if field not in payload and field not in required_fields:
            continue

        value = payload.get(field)
        if value is None:
            if field in required_fields:
                return None, f"{field} is required."
            values[field] = None
            continue
        if not isinstance(value, str):
            return None, f"{field} must be a string."

        value = value.strip()
        if not value:
            if field in required_fields:
                return None, f"{field} is required."
            values[field] = None
            continue
        if len(value) > max_length:
            return None, f"{field} must be at most {max_length} characters."
        values[field] = value
    return values, None


def validate_integer_field(value, field, minimum=None, maximum=None):
    if isinstance(value, bool) or not isinstance(value, int):
        return None, f"{field} must be an integer."
    if minimum is not None and value < minimum:
        return None, f"{field} must be at least {minimum}."
    if maximum is not None and value > maximum:
        return None, f"{field} must be at most {maximum}."
    return value, None


def parse_uuid(value, field):
    if not isinstance(value, str):
        return None, f"{field} must be a UUID."
    try:
        return UUID(value), None
    except ValueError:
        return None, f"{field} must be a UUID."


def get_owned_record(model, raw_id, care_home_id, resource_name):
    record_id, error = parse_uuid(raw_id, f"{resource_name} ID")
    if error:
        return None, error_response(error, 400)
    record = db.session.scalar(
        select(model).where(
            model.id == record_id,
            model.care_home_id == care_home_id,
        )
    )
    if record is None:
        return None, error_response(f"{resource_name} not found.", 404)
    return record, None


def parse_datetime_fields(payload, field_names):
    values = {}
    for field in field_names:
        if field not in payload:
            continue
        value = payload[field]
        if value is None:
            values[field] = None
            continue
        if not isinstance(value, str):
            return None, f"{field} must be an ISO 8601 timestamp."

        try:
            parsed = datetime.fromisoformat(
                value[:-1] + "+00:00" if value.endswith("Z") else value
            )
        except ValueError:
            return None, f"{field} must be an ISO 8601 timestamp."
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            return None, f"{field} must include a timezone."
        values[field] = parsed.astimezone(timezone.utc)
    return values, None


def serialize_datetime(value):
    if value is None:
        return None
    return value.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
