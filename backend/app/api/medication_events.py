from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import get_current_user, permission_required
from ..extensions import db
from ..models import DoseSchedule, MedicationEvent, MedicationPlan
from ..models.base import utc_now
from ..models.medication_event import MEDICATION_EVENT_STATUSES
from .common import (
    error_response,
    get_owned_record,
    parse_datetime_fields,
    parse_uuid,
    read_json_payload,
    serialize_datetime,
    validate_text_fields,
)

medication_events_blueprint = Blueprint("medication_events", __name__)


def _serialize_medication_event(event):
    return {
        "id": str(event.id),
        "medication_plan_id": (
            str(event.medication_plan_id) if event.medication_plan_id else None
        ),
        "dose_schedule_id": (
            str(event.dose_schedule_id) if event.dose_schedule_id else None
        ),
        "patient_id": str(event.patient_id),
        "medicine_id": str(event.medicine_id),
        "patient_name": event.patient_name,
        "medicine_name": event.medicine_name,
        "scheduled_at": serialize_datetime(event.scheduled_at),
        "period": event.period,
        "status": event.status,
        "source": event.source,
        "status_updated_at": serialize_datetime(event.status_updated_at),
        "confirmation_method": event.confirmation_method,
        "confirmed_at": serialize_datetime(event.confirmed_at),
        "confirmed_by_user_id": (
            str(event.confirmed_by_user_id) if event.confirmed_by_user_id else None
        ),
        "created_at": serialize_datetime(event.created_at),
        "updated_at": serialize_datetime(event.updated_at),
    }


@medication_events_blueprint.get("")
@permission_required("medication_events:read")
def list_medication_events():
    current_user = get_current_user()
    events = db.session.scalars(
        select(MedicationEvent)
        .where(MedicationEvent.care_home_id == current_user.care_home_id)
        .order_by(MedicationEvent.scheduled_at.desc(), MedicationEvent.id)
    ).all()
    return jsonify(
        {"medication_events": [_serialize_medication_event(event) for event in events]}
    ), 200


@medication_events_blueprint.get("/<event_id>")
@permission_required("medication_events:read")
def get_medication_event(event_id):
    current_user = get_current_user()
    event, error = get_owned_record(
        MedicationEvent,
        event_id,
        current_user.care_home_id,
        "Medication event",
    )
    if error:
        return error
    return jsonify({"medication_event": _serialize_medication_event(event)}), 200


@medication_events_blueprint.post("")
@permission_required("medication_events:write")
def create_medication_event():
    payload, error = read_json_payload(
        {"medication_plan_id", "dose_schedule_id", "scheduled_at", "period"},
        {"medication_plan_id", "scheduled_at"},
    )
    if error:
        return error

    plan_id, error = parse_uuid(payload["medication_plan_id"], "medication_plan_id")
    if error:
        return error_response(error, 400)
    schedule_id = None
    if payload.get("dose_schedule_id") is not None:
        schedule_id, error = parse_uuid(payload["dose_schedule_id"], "dose_schedule_id")
        if error:
            return error_response(error, 400)
    dates, error = parse_datetime_fields(payload, ("scheduled_at",))
    if error:
        return error_response(error, 400)
    scheduled_at = dates.get("scheduled_at")
    if scheduled_at is None:
        return error_response("scheduled_at is required.", 400)
    period_values, error = validate_text_fields(payload, {"period": 20})
    if error:
        return error_response(error, 400)

    current_user = get_current_user()
    plan = db.session.scalar(
        select(MedicationPlan).where(
            MedicationPlan.id == plan_id,
            MedicationPlan.care_home_id == current_user.care_home_id,
        )
    )
    if plan is None:
        return error_response("Medication plan not found.", 404)
    if not plan.is_active or not plan.patient.is_active or not plan.medicine.is_active:
        return error_response(
            "A new medication event requires an active plan, patient, and medicine.",
            409,
        )

    schedule = None
    if schedule_id is not None:
        schedule = db.session.scalar(
            select(DoseSchedule).where(
                DoseSchedule.id == schedule_id,
                DoseSchedule.plan_id == plan.id,
            )
        )
        if schedule is None:
            return error_response(
                "Dose schedule does not belong to the selected medication plan.",
                400,
            )

    event = MedicationEvent(
        care_home_id=current_user.care_home_id,
        medication_plan_id=plan.id,
        dose_schedule_id=schedule.id if schedule else None,
        patient_id=plan.patient_id,
        medicine_id=plan.medicine_id,
        patient_name=plan.patient.name,
        medicine_name=plan.medicine.name,
        scheduled_at=scheduled_at,
        period=schedule.period if schedule else period_values.get("period"),
        status="Scheduled",
        source="manual",
        status_updated_at=utc_now(),
        confirmation_method=None,
        confirmed_at=None,
        confirmed_by_user_id=None,
    )
    db.session.add(event)
    try:
        db.session.commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        return error_response("Medication event could not be created.", 409)
    return jsonify({"medication_event": _serialize_medication_event(event)}), 201


@medication_events_blueprint.patch("/<event_id>/status")
@permission_required("medication_events:write")
def update_medication_event_status(event_id):
    payload, error = read_json_payload({"status"}, {"status"})
    if error:
        return error
    status = payload["status"]
    if not isinstance(status, str) or status not in MEDICATION_EVENT_STATUSES:
        return error_response(
            "Invalid medication event status.",
            400,
        )

    current_user = get_current_user()
    event, error = get_owned_record(
        MedicationEvent,
        event_id,
        current_user.care_home_id,
        "Medication event",
    )
    if error:
        return error
    event.status = status
    event.status_updated_at = utc_now()
    try:
        db.session.commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        return error_response("Medication event status could not be updated.", 409)
    return jsonify({"medication_event": _serialize_medication_event(event)}), 200
