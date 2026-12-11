from flask import Blueprint, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from ..auth.permissions import get_current_user, permission_required
from ..extensions import db
from ..models import Delivery, MedicationEvent
from ..models.base import utc_now
from ..models.delivery import DELIVERY_STATUSES
from .common import (
    error_response,
    get_owned_record,
    parse_datetime_fields,
    parse_uuid,
    read_json_payload,
    serialize_datetime,
    validate_text_fields,
)

deliveries_blueprint = Blueprint("deliveries", __name__)


def _serialize_delivery(delivery):
    return {
        "id": str(delivery.id),
        "medication_event_id": (
            str(delivery.medication_event_id)
            if delivery.medication_event_id
            else None
        ),
        "medication_plan_id": (
            str(delivery.medication_plan_id) if delivery.medication_plan_id else None
        ),
        "patient_id": str(delivery.patient_id) if delivery.patient_id else None,
        "patient_name": delivery.patient_name,
        "medicine_name": delivery.medicine_name,
        "station": delivery.station,
        "status": delivery.status,
        "scheduled_at": serialize_datetime(delivery.scheduled_at),
        "completed_at": serialize_datetime(delivery.completed_at),
        "confirmation_method": delivery.confirmation_method,
        "confirmed_at": serialize_datetime(delivery.confirmed_at),
        "confirmed_by_user_id": (
            str(delivery.confirmed_by_user_id)
            if delivery.confirmed_by_user_id
            else None
        ),
        "created_at": serialize_datetime(delivery.created_at),
        "updated_at": serialize_datetime(delivery.updated_at),
    }


@deliveries_blueprint.get("")
@permission_required("deliveries:read")
def list_deliveries():
    current_user = get_current_user()
    deliveries = db.session.scalars(
        select(Delivery)
        .where(Delivery.care_home_id == current_user.care_home_id)
        .order_by(Delivery.scheduled_at.desc(), Delivery.id)
    ).all()
    return jsonify({"deliveries": [_serialize_delivery(item) for item in deliveries]}), 200


@deliveries_blueprint.get("/<delivery_id>")
@permission_required("deliveries:read")
def get_delivery(delivery_id):
    current_user = get_current_user()
    delivery, error = get_owned_record(
        Delivery, delivery_id, current_user.care_home_id, "Delivery"
    )
    if error:
        return error
    return jsonify({"delivery": _serialize_delivery(delivery)}), 200


@deliveries_blueprint.post("")
@permission_required("deliveries:write")
def create_delivery():
    payload, error = read_json_payload(
        {"medication_event_id", "scheduled_at", "station"},
        {"medication_event_id"},
    )
    if error:
        return error

    event_id, error = parse_uuid(payload["medication_event_id"], "medication_event_id")
    if error:
        return error_response(error, 400)
    dates, error = parse_datetime_fields(payload, ("scheduled_at",))
    if error:
        return error_response(error, 400)
    station_values, error = validate_text_fields(payload, {"station": 80})
    if error:
        return error_response(error, 400)

    current_user = get_current_user()
    event = db.session.scalar(
        select(MedicationEvent).where(
            MedicationEvent.id == event_id,
            MedicationEvent.care_home_id == current_user.care_home_id,
        )
    )
    if event is None:
        return error_response("Medication event not found.", 404)
    if event.status not in {"Scheduled", "Pending"}:
        return error_response(
            "A delivery record can only be scheduled for a Scheduled or Pending event.",
            409,
        )

    existing_delivery = db.session.scalar(
        select(Delivery.id).where(
            Delivery.care_home_id == current_user.care_home_id,
            Delivery.medication_event_id == event.id,
        )
    )
    if existing_delivery is not None:
        return error_response(
            "A delivery record already exists for this medication event.",
            409,
        )

    station = station_values.get("station")
    if station is None and event.patient is not None:
        station = event.patient.station
    delivery = Delivery(
        care_home_id=current_user.care_home_id,
        medication_event_id=event.id,
        medication_plan_id=event.medication_plan_id,
        patient_id=event.patient_id,
        patient_name=event.patient_name,
        medicine_name=event.medicine_name,
        station=station,
        status="Scheduled",
        scheduled_at=dates.get("scheduled_at") or event.scheduled_at,
        completed_at=None,
        confirmation_method=None,
        confirmed_at=None,
        confirmed_by_user_id=None,
    )
    db.session.add(delivery)
    try:
        db.session.commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        return error_response("Delivery record could not be created.", 409)
    return jsonify({"delivery": _serialize_delivery(delivery)}), 201


@deliveries_blueprint.patch("/<delivery_id>/status")
@permission_required("deliveries:write")
def update_delivery_status(delivery_id):
    payload, error = read_json_payload({"status"}, {"status"})
    if error:
        return error
    status = payload["status"]
    if not isinstance(status, str) or status not in DELIVERY_STATUSES:
        return error_response("Invalid delivery status.", 400)

    current_user = get_current_user()
    delivery, error = get_owned_record(
        Delivery, delivery_id, current_user.care_home_id, "Delivery"
    )
    if error:
        return error

    if delivery.status != status:
        if status == "Completed":
            delivery.completed_at = utc_now()
        elif delivery.status == "Completed":
            delivery.completed_at = None
        delivery.status = status
    elif status == "Completed" and delivery.completed_at is None:
        delivery.completed_at = utc_now()

    try:
        db.session.commit()
    except (ValueError, IntegrityError):
        db.session.rollback()
        return error_response("Delivery status could not be updated.", 409)
    return jsonify({"delivery": _serialize_delivery(delivery)}), 200
