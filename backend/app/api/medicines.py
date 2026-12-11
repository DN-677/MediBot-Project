from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import get_current_user, permission_required
from ..extensions import db
from ..models import Medicine
from .common import (
    error_response,
    get_owned_record,
    read_json_payload,
    serialize_datetime,
    validate_text_fields,
)

medicines_blueprint = Blueprint("medicines", __name__)

_MEDICINE_TEXT_FIELDS = {
    "medicine_code": 80,
    "name": 120,
    "legacy_id": 100,
    "description": 10000,
    "notes": 10000,
}


def _serialize_medicine(medicine):
    return {
        "id": str(medicine.id),
        "legacy_id": medicine.legacy_id,
        "medicine_code": medicine.medicine_code,
        "name": medicine.name,
        "description": medicine.description,
        "notes": medicine.notes,
        "is_active": medicine.is_active,
        "created_at": serialize_datetime(medicine.created_at),
        "updated_at": serialize_datetime(medicine.updated_at),
        "deactivated_at": serialize_datetime(medicine.deactivated_at),
    }


@medicines_blueprint.get("")
@permission_required("medicines:read")
def list_medicines():
    current_user = get_current_user()
    medicines = db.session.scalars(
        select(Medicine)
        .where(Medicine.care_home_id == current_user.care_home_id)
        .order_by(Medicine.name, Medicine.medicine_code)
    ).all()
    return jsonify({"medicines": [_serialize_medicine(medicine) for medicine in medicines]}), 200


@medicines_blueprint.get("/<medicine_id>")
@permission_required("medicines:read")
def get_medicine(medicine_id):
    current_user = get_current_user()
    medicine, error = get_owned_record(
        Medicine, medicine_id, current_user.care_home_id, "Medicine"
    )
    if error:
        return error
    return jsonify({"medicine": _serialize_medicine(medicine)}), 200


@medicines_blueprint.post("")
@permission_required("medicines:write")
def create_medicine():
    payload, error = read_json_payload(
        set(_MEDICINE_TEXT_FIELDS),
        {"medicine_code", "name"},
    )
    if error:
        return error

    values, error = validate_text_fields(
        payload,
        _MEDICINE_TEXT_FIELDS,
        {"medicine_code", "name"},
    )
    if error:
        return error_response(error, 400)
    values["medicine_code"] = values["medicine_code"].upper()

    current_user = get_current_user()
    duplicate = db.session.scalar(
        select(Medicine.id).where(
            Medicine.care_home_id == current_user.care_home_id,
            Medicine.medicine_code == values["medicine_code"],
        )
    )
    if duplicate is not None:
        return error_response("A medicine with that code already exists.", 409)

    try:
        medicine = Medicine(
            care_home_id=current_user.care_home_id,
            **values,
        )
        db.session.add(medicine)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response("A medicine with that code already exists.", 409)
    return jsonify({"medicine": _serialize_medicine(medicine)}), 201


@medicines_blueprint.patch("/<medicine_id>")
@permission_required("medicines:write")
def update_medicine(medicine_id):
    payload, error = read_json_payload(set(_MEDICINE_TEXT_FIELDS))
    if error:
        return error
    if not payload:
        return error_response("At least one field must be provided.", 400)

    values, error = validate_text_fields(
        payload,
        _MEDICINE_TEXT_FIELDS,
        set(payload) & {"medicine_code", "name"},
    )
    if error:
        return error_response(error, 400)
    if "medicine_code" in values and values["medicine_code"] is not None:
        values["medicine_code"] = values["medicine_code"].upper()

    current_user = get_current_user()
    medicine, error = get_owned_record(
        Medicine, medicine_id, current_user.care_home_id, "Medicine"
    )
    if error:
        return error
    if not medicine.is_active:
        return error_response("Deactivated medicines cannot be updated.", 409)
    if "medicine_code" in values and values["medicine_code"] is not None:
        duplicate = db.session.scalar(
            select(Medicine.id).where(
                Medicine.care_home_id == current_user.care_home_id,
                Medicine.medicine_code == values["medicine_code"],
                Medicine.id != medicine.id,
            )
        )
        if duplicate is not None:
            return error_response("A medicine with that code already exists.", 409)

    try:
        for field, value in values.items():
            setattr(medicine, field, value)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response("A medicine with that code already exists.", 409)
    return jsonify({"medicine": _serialize_medicine(medicine)}), 200


@medicines_blueprint.post("/<medicine_id>/deactivate")
@permission_required("medicines:write")
def deactivate_medicine(medicine_id):
    current_user = get_current_user()
    medicine, error = get_owned_record(
        Medicine, medicine_id, current_user.care_home_id, "Medicine"
    )
    if error:
        return error
    if not medicine.is_active:
        return error_response("Medicine is already inactive.", 409)

    medicine.deactivate()
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("Medicine could not be deactivated.", 409)
    return jsonify({"medicine": _serialize_medicine(medicine)}), 200
