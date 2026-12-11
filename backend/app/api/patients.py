from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import get_current_user, permission_required
from ..extensions import db
from ..models import Patient
from ..models.base import utc_now
from .common import (
    error_response,
    get_owned_record,
    read_json_payload,
    serialize_datetime,
    validate_integer_field,
    validate_text_fields,
)

patients_blueprint = Blueprint("patients", __name__)

_PATIENT_TEXT_FIELDS = {
    "name": 120,
    "legacy_id": 100,
    "room": 50,
    "bed_number": 20,
    "station": 80,
    "medication_status": 80,
    "condition": 10000,
}


def _serialize_patient(patient):
    return {
        "id": str(patient.id),
        "legacy_id": patient.legacy_id,
        "name": patient.name,
        "age": patient.age,
        "room": patient.room,
        "bed_number": patient.bed_number,
        "station": patient.station,
        "medication_status": patient.medication_status,
        "condition": patient.condition,
        "is_active": patient.is_active,
        "created_at": serialize_datetime(patient.created_at),
        "updated_at": serialize_datetime(patient.updated_at),
        "deactivated_at": serialize_datetime(patient.deactivated_at),
    }


@patients_blueprint.get("")
@permission_required("patients:read")
def list_patients():
    current_user = get_current_user()
    patients = db.session.scalars(
        select(Patient)
        .where(Patient.care_home_id == current_user.care_home_id)
        .order_by(Patient.name, Patient.id)
    ).all()
    return jsonify({"patients": [_serialize_patient(patient) for patient in patients]}), 200


@patients_blueprint.get("/<patient_id>")
@permission_required("patients:read")
def get_patient(patient_id):
    current_user = get_current_user()
    patient, error = get_owned_record(
        Patient, patient_id, current_user.care_home_id, "Patient"
    )
    if error:
        return error
    return jsonify({"patient": _serialize_patient(patient)}), 200


@patients_blueprint.post("")
@permission_required("patients:write")
def create_patient():
    allowed_fields = set(_PATIENT_TEXT_FIELDS) | {"age"}
    payload, error = read_json_payload(allowed_fields, {"name", "age"})
    if error:
        return error

    values, error = validate_text_fields(
        payload,
        _PATIENT_TEXT_FIELDS,
        {"name"},
    )
    if error:
        return error_response(error, 400)
    age, error = validate_integer_field(payload["age"], "age", 0, 120)
    if error:
        return error_response(error, 400)

    current_user = get_current_user()
    try:
        patient = Patient(
            care_home_id=current_user.care_home_id,
            age=age,
            **values,
        )
        db.session.add(patient)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response("Patient could not be created.", 409)
    return jsonify({"patient": _serialize_patient(patient)}), 201


@patients_blueprint.patch("/<patient_id>")
@permission_required("patients:write")
def update_patient(patient_id):
    allowed_fields = set(_PATIENT_TEXT_FIELDS) | {"age"}
    payload, error = read_json_payload(allowed_fields)
    if error:
        return error
    if not payload:
        return error_response("At least one field must be provided.", 400)

    values, error = validate_text_fields(
        payload,
        _PATIENT_TEXT_FIELDS,
        set(payload) & {"name"},
    )
    if error:
        return error_response(error, 400)
    if "age" in payload:
        values["age"], error = validate_integer_field(payload["age"], "age", 0, 120)
        if error:
            return error_response(error, 400)

    current_user = get_current_user()
    patient, error = get_owned_record(
        Patient, patient_id, current_user.care_home_id, "Patient"
    )
    if error:
        return error
    if not patient.is_active:
        return error_response("Deactivated patients cannot be updated.", 409)

    try:
        for field, value in values.items():
            setattr(patient, field, value)
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response("Patient could not be updated.", 409)
    return jsonify({"patient": _serialize_patient(patient)}), 200


@patients_blueprint.post("/<patient_id>/deactivate")
@permission_required("patients:write")
def deactivate_patient(patient_id):
    current_user = get_current_user()
    patient, error = get_owned_record(
        Patient, patient_id, current_user.care_home_id, "Patient"
    )
    if error:
        return error
    if not patient.is_active:
        return error_response("Patient is already inactive.", 409)

    patient.is_active = False
    patient.deactivated_at = utc_now()
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("Patient could not be deactivated.", 409)
    return jsonify({"patient": _serialize_patient(patient)}), 200
