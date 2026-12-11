import re
from datetime import time

from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from ..auth.permissions import get_current_user, permission_required
from ..extensions import db
from ..models import DoseSchedule, MedicationEvent, MedicationPlan, Medicine, Patient
from ..models.base import utc_now
from .common import (
    error_response,
    get_owned_record,
    parse_datetime_fields,
    parse_uuid,
    read_json_payload,
    serialize_datetime,
    validate_text_fields,
)

medication_plans_blueprint = Blueprint("medication_plans", __name__)

_PLAN_TEXT_FIELDS = {
    "legacy_id": 100,
    "quantity": 80,
    "dosage_instructions": 10000,
    "notes": 10000,
    "schedule_note": 10000,
}
_SCHEDULE_TIME_PATTERN = re.compile(r"^\d{2}:\d{2}(?::\d{2})?$")


def _serialize_dose_schedule(schedule):
    return {
        "id": str(schedule.id),
        "period": schedule.period,
        "time": schedule.time.isoformat(timespec="minutes"),
        "created_at": serialize_datetime(schedule.created_at),
        "updated_at": serialize_datetime(schedule.updated_at),
    }


def _serialize_plan(plan):
    return {
        "id": str(plan.id),
        "patient_id": str(plan.patient_id),
        "medicine_id": str(plan.medicine_id),
        "legacy_id": plan.legacy_id,
        "quantity": plan.quantity,
        "dosage_instructions": plan.dosage_instructions,
        "notes": plan.notes,
        "schedule_note": plan.schedule_note,
        "start_at": serialize_datetime(plan.start_at),
        "end_at": serialize_datetime(plan.end_at),
        "is_active": plan.is_active,
        "created_at": serialize_datetime(plan.created_at),
        "updated_at": serialize_datetime(plan.updated_at),
        "deactivated_at": serialize_datetime(plan.deactivated_at),
        "dose_schedules": [
            _serialize_dose_schedule(schedule)
            for schedule in plan.dose_schedules
        ],
    }


def _parse_dose_schedules(value):
    if not isinstance(value, list):
        return None, "dose_schedules must be a list."

    schedules = []
    seen = set()
    for index, item in enumerate(value):
        if not isinstance(item, dict):
            return None, f"dose_schedules[{index}] must be an object."
        unexpected = set(item) - {"period", "time"}
        if unexpected:
            field = sorted(unexpected)[0]
            return None, f"Unexpected dose schedule field: {field}."
        if "period" not in item or "time" not in item:
            return None, f"dose_schedules[{index}] requires period and time."

        text_values, error = validate_text_fields(
            item,
            {"period": 20},
            {"period"},
        )
        if error:
            return None, f"dose_schedules[{index}].{error}"
        time_value = item["time"]
        if (
            not isinstance(time_value, str)
            or not _SCHEDULE_TIME_PATTERN.fullmatch(time_value)
        ):
            return None, f"dose_schedules[{index}].time must use HH:MM or HH:MM:SS."
        try:
            parsed_time = time.fromisoformat(time_value)
        except ValueError:
            return None, f"dose_schedules[{index}].time is not a valid time."

        key = (text_values["period"].casefold(), parsed_time)
        if key in seen:
            return None, "Dose schedules cannot repeat the same period and time."
        seen.add(key)
        schedules.append({"period": text_values["period"], "time": parsed_time})
    return schedules, None


def _validate_plan_dates(payload, current_start=None, current_end=None):
    values, error = parse_datetime_fields(payload, ("start_at", "end_at"))
    if error:
        return None, error
    start_at = values.get("start_at", current_start)
    end_at = values.get("end_at", current_end)
    if start_at is not None and end_at is not None and end_at < start_at:
        return None, "end_at must be after or equal to start_at."
    return values, None


def _active_relationship(model, record_id, care_home_id, label):
    record = db.session.scalar(
        select(model).where(
            model.id == record_id,
            model.care_home_id == care_home_id,
        )
    )
    if record is None:
        return None, error_response(f"{label} not found.", 404)
    if not record.is_active:
        return None, error_response(f"Deactivated {label.lower()} cannot be assigned.", 409)
    return record, None


def _replace_dose_schedules(plan, desired_schedules):
    existing = db.session.scalars(
        select(DoseSchedule)
        .join(MedicationPlan, DoseSchedule.plan_id == MedicationPlan.id)
        .where(
            DoseSchedule.plan_id == plan.id,
            MedicationPlan.care_home_id == plan.care_home_id,
        )
    ).all()
    if not existing:
        for schedule in desired_schedules:
            db.session.add(DoseSchedule(plan_id=plan.id, **schedule))
        return None

    existing_ids = [schedule.id for schedule in existing]
    referenced_ids = set(
        db.session.scalars(
            select(MedicationEvent.dose_schedule_id)
            .where(
                MedicationEvent.care_home_id == plan.care_home_id,
                MedicationEvent.medication_plan_id == plan.id,
                MedicationEvent.dose_schedule_id.in_(existing_ids),
            )
            .distinct()
        ).all()
    )
    immutable_keys = {
        (schedule.period.casefold(), schedule.time)
        for schedule in existing
        if schedule.id in referenced_ids
    }
    desired_keys = {
        (schedule["period"].casefold(), schedule["time"])
        for schedule in desired_schedules
    }
    if not immutable_keys.issubset(desired_keys):
        return error_response(
            "Schedules referenced by medication history must be retained.",
            409,
        )

    for schedule in existing:
        if schedule.id not in referenced_ids:
            db.session.delete(schedule)
    for schedule in desired_schedules:
        key = (schedule["period"].casefold(), schedule["time"])
        if key not in immutable_keys:
            db.session.add(DoseSchedule(plan_id=plan.id, **schedule))
    return None


@medication_plans_blueprint.get("")
@permission_required("medication_plans:read")
def list_medication_plans():
    current_user = get_current_user()
    plans = db.session.scalars(
        select(MedicationPlan)
        .options(selectinload(MedicationPlan.dose_schedules))
        .where(MedicationPlan.care_home_id == current_user.care_home_id)
        .order_by(MedicationPlan.created_at.desc(), MedicationPlan.id)
    ).all()
    return jsonify({"medication_plans": [_serialize_plan(plan) for plan in plans]}), 200


@medication_plans_blueprint.get("/<plan_id>")
@permission_required("medication_plans:read")
def get_medication_plan(plan_id):
    current_user = get_current_user()
    plan, error = get_owned_record(
        MedicationPlan, plan_id, current_user.care_home_id, "Medication plan"
    )
    if error:
        return error
    return jsonify({"medication_plan": _serialize_plan(plan)}), 200


@medication_plans_blueprint.post("")
@permission_required("medication_plans:write")
def create_medication_plan():
    allowed_fields = (
        set(_PLAN_TEXT_FIELDS)
        | {"patient_id", "medicine_id", "start_at", "end_at", "dose_schedules"}
    )
    payload, error = read_json_payload(
        allowed_fields,
        {"patient_id", "medicine_id"},
    )
    if error:
        return error

    values, error = validate_text_fields(payload, _PLAN_TEXT_FIELDS)
    if error:
        return error_response(error, 400)
    patient_id, error = parse_uuid(payload["patient_id"], "patient_id")
    if error:
        return error_response(error, 400)
    medicine_id, error = parse_uuid(payload["medicine_id"], "medicine_id")
    if error:
        return error_response(error, 400)
    dates, error = _validate_plan_dates(payload)
    if error:
        return error_response(error, 400)
    schedules = None
    if "dose_schedules" in payload:
        schedules, error = _parse_dose_schedules(payload["dose_schedules"])
        if error:
            return error_response(error, 400)

    current_user = get_current_user()
    patient, error = _active_relationship(
        Patient, patient_id, current_user.care_home_id, "Patient"
    )
    if error:
        return error
    medicine, error = _active_relationship(
        Medicine, medicine_id, current_user.care_home_id, "Medicine"
    )
    if error:
        return error

    plan = MedicationPlan(
        care_home_id=current_user.care_home_id,
        patient_id=patient.id,
        medicine_id=medicine.id,
        **values,
        **dates,
    )
    db.session.add(plan)
    try:
        db.session.flush()
        if schedules is not None:
            for schedule in schedules:
                db.session.add(DoseSchedule(plan_id=plan.id, **schedule))
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response(
            "Medication plan or dose schedules conflict with existing records.",
            409,
        )
    return jsonify({"medication_plan": _serialize_plan(plan)}), 201


@medication_plans_blueprint.patch("/<plan_id>")
@permission_required("medication_plans:write")
def update_medication_plan(plan_id):
    allowed_fields = (
        set(_PLAN_TEXT_FIELDS)
        | {"patient_id", "medicine_id", "start_at", "end_at", "dose_schedules"}
    )
    payload, error = read_json_payload(allowed_fields)
    if error:
        return error
    if not payload:
        return error_response("At least one field must be provided.", 400)

    values, error = validate_text_fields(payload, _PLAN_TEXT_FIELDS)
    if error:
        return error_response(error, 400)
    dates, error = _validate_plan_dates(payload)
    if error:
        return error_response(error, 400)
    schedules = None
    if "dose_schedules" in payload:
        schedules, error = _parse_dose_schedules(payload["dose_schedules"])
        if error:
            return error_response(error, 400)

    current_user = get_current_user()
    plan, error = get_owned_record(
        MedicationPlan, plan_id, current_user.care_home_id, "Medication plan"
    )
    if error:
        return error
    if not plan.is_active:
        return error_response("Deactivated medication plans cannot be updated.", 409)

    patient = plan.patient
    medicine = plan.medicine
    if "patient_id" in payload:
        patient_id, error = parse_uuid(payload["patient_id"], "patient_id")
        if error:
            return error_response(error, 400)
        patient, error = _active_relationship(
            Patient, patient_id, current_user.care_home_id, "Patient"
        )
        if error:
            return error
        values["patient_id"] = patient.id
    if "medicine_id" in payload:
        medicine_id, error = parse_uuid(payload["medicine_id"], "medicine_id")
        if error:
            return error_response(error, 400)
        medicine, error = _active_relationship(
            Medicine, medicine_id, current_user.care_home_id, "Medicine"
        )
        if error:
            return error
        values["medicine_id"] = medicine.id

    relationships_changed = (
        patient.id != plan.patient_id or medicine.id != plan.medicine_id
    )
    if relationships_changed:
        has_history = db.session.scalar(
            select(MedicationEvent.id)
            .where(
                MedicationEvent.care_home_id == current_user.care_home_id,
                MedicationEvent.medication_plan_id == plan.id,
            )
            .limit(1)
        )
        if has_history is not None:
            return error_response(
                "Patient or medicine links cannot change after medication history exists.",
                409,
            )

    if dates:
        start_at = dates.get("start_at", plan.start_at)
        end_at = dates.get("end_at", plan.end_at)
        if start_at is not None and end_at is not None and end_at < start_at:
            return error_response(
                "end_at must be after or equal to start_at.",
                400,
            )

    if schedules is not None:
        schedule_error = _replace_dose_schedules(plan, schedules)
        if schedule_error:
            return schedule_error
    for field, value in values.items():
        setattr(plan, field, value)
    for field, value in dates.items():
        setattr(plan, field, value)

    try:
        db.session.commit()
    except ValueError as error:
        db.session.rollback()
        return error_response(str(error), 400)
    except IntegrityError:
        db.session.rollback()
        return error_response(
            "Medication plan or dose schedules conflict with existing records.",
            409,
        )
    return jsonify({"medication_plan": _serialize_plan(plan)}), 200


@medication_plans_blueprint.post("/<plan_id>/deactivate")
@permission_required("medication_plans:write")
def deactivate_medication_plan(plan_id):
    current_user = get_current_user()
    plan, error = get_owned_record(
        MedicationPlan, plan_id, current_user.care_home_id, "Medication plan"
    )
    if error:
        return error
    if not plan.is_active:
        return error_response("Medication plan is already inactive.", 409)

    plan.deactivated_at = utc_now()
    plan.is_active = False
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error_response("Medication plan could not be deactivated.", 409)
    return jsonify({"medication_plan": _serialize_plan(plan)}), 200
