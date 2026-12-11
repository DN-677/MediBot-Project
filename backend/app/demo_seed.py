from datetime import datetime, time, timedelta, timezone

import click
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import SQLAlchemyError

from .extensions import db
from .models import (
    ActivityLog,
    CareHome,
    Delivery,
    DoseSchedule,
    MedicationEvent,
    MedicationPlan,
    Medicine,
    Patient,
)

DEMO_NOTICE = (
    "FICTIONAL DEMONSTRATION ONLY — NOT A MEDICAL PRESCRIPTION. "
    "DO NOT ADMINISTER."
)
_SEED_VERSION = "demo-v1"
_SCHEDULES = (
    ("Morning", time(8, 0)),
    ("Afternoon", time(13, 0)),
    ("Evening", time(19, 0)),
)
_SEED_SCHEDULE_KEYS = frozenset(_SCHEDULES)
_EVENT_STATUSES = ("Delivered", "Pending", "Missed")

_PATIENTS = (
    ("Asha Menon", 76, "A-01", "01", "Station 01"),
    ("Devendra Rao", 83, "A-02", "02", "Station 02"),
    ("Farida Khan", 71, "A-03", "03", "Station 03"),
    ("Gopal Iyer", 88, "A-04", "04", "Station 04"),
    ("Indira Kulkarni", 79, "B-01", "05", "Station 05"),
    ("Kavita Das", 92, "B-02", "06", "Station 06"),
    ("Mohanlal Shah", 85, "B-03", "07", "Station 07"),
    ("Nalini Reddy", 68, "B-04", "08", "Station 08"),
    ("Prakash Nair", 90, "C-01", "09", "Station 09"),
    ("Savitri Joshi", 81, "C-02", "10", "Station 10"),
)

_MEDICINES = (
    ("Paracetamol", "Pain relief catalogue example"),
    ("Calcium and Vitamin D", "Supplement catalogue example"),
    ("Amlodipine", "Blood pressure catalogue example"),
    ("Metformin", "Blood glucose catalogue example"),
    ("Atorvastatin", "Cholesterol catalogue example"),
    ("Omeprazole", "Stomach acid catalogue example"),
    ("Levothyroxine", "Thyroid catalogue example"),
    ("Losartan", "Blood pressure catalogue example"),
    ("Vitamin B12", "Supplement catalogue example"),
    ("Cetirizine", "Allergy catalogue example"),
)


def _lock_seed_transaction():
    dialect = db.engine.dialect.name
    if dialect == "sqlite":
        db.session.execute(text("BEGIN IMMEDIATE"))
    else:
        raise click.ClickException(
            "Demo seeding is restricted to the local SQLite database; "
            f"current database dialect is {dialect}."
        )


def _homely_care_home():
    homes = db.session.scalars(
        select(CareHome).where(
            or_(
                func.lower(CareHome.name) == "homely",
                func.lower(CareHome.slug) == "homely",
            )
        )
    ).all()
    if not homes:
        raise click.ClickException(
            "The existing Homely care home was not found; no care home was created."
        )
    if len(homes) != 1:
        raise click.ClickException(
            "More than one care home matches Homely; no data was seeded."
        )
    if not homes[0].is_active:
        raise click.ClickException(
            "The existing Homely care home is inactive; no data was seeded."
        )
    return homes[0]


def _single_or_none(statement, label):
    records = db.session.scalars(statement).all()
    if len(records) > 1:
        raise click.ClickException(
            f"Multiple existing records match {label}; no data was seeded."
        )
    return records[0] if records else None


def _seed_patients(care_home, counts):
    patients = []
    for index, (name, age, room, bed_number, station) in enumerate(_PATIENTS, 1):
        marker = f"{_SEED_VERSION}-patient-{index:02d}"
        patient = _single_or_none(
            select(Patient).where(
                Patient.care_home_id == care_home.id,
                Patient.legacy_id == marker,
            ),
            marker,
        )
        if patient is None:
            patient = Patient(
                care_home_id=care_home.id,
                legacy_id=marker,
                name=name,
                age=age,
                room=room,
                bed_number=bed_number,
                station=station,
                medication_status="Demonstration record",
                condition="Fictional demonstration profile",
            )
            db.session.add(patient)
            db.session.flush()
            counts["patients"] += 1
        elif patient.name != name:
            raise click.ClickException(
                f"Seed marker {marker} conflicts with an existing patient; no data was changed."
            )
        patients.append(patient)
    return patients


def _seed_medicines(care_home, counts):
    medicines = []
    for index, (name, description) in enumerate(_MEDICINES, 1):
        marker = f"{_SEED_VERSION}-medicine-{index:02d}"
        code = f"DEMO-IN-{index:02d}"
        medicine = _single_or_none(
            select(Medicine).where(
                Medicine.care_home_id == care_home.id,
                or_(
                    Medicine.legacy_id == marker,
                    Medicine.medicine_code == code,
                ),
            ),
            marker,
        )
        if medicine is None:
            medicine = Medicine(
                care_home_id=care_home.id,
                legacy_id=marker,
                medicine_code=code,
                name=name,
                description=f"{description}. Fictional demo entry; not prescribing information.",
                notes=DEMO_NOTICE,
            )
            db.session.add(medicine)
            db.session.flush()
            counts["medicines"] += 1
        elif medicine.legacy_id != marker or medicine.medicine_code != code:
            raise click.ClickException(
                f"Seed medicine identifier {code} conflicts with an existing record; no data was changed."
            )
        medicines.append(medicine)
    return medicines


def _seed_plans(care_home, patients, medicines, counts):
    plans = []
    for index, (patient, medicine) in enumerate(zip(patients, medicines), 1):
        marker = f"{_SEED_VERSION}-plan-{index:02d}"
        plan = _single_or_none(
            select(MedicationPlan).where(
                MedicationPlan.care_home_id == care_home.id,
                MedicationPlan.legacy_id == marker,
            ),
            marker,
        )
        if plan is None:
            plan = MedicationPlan(
                care_home_id=care_home.id,
                patient_id=patient.id,
                medicine_id=medicine.id,
                legacy_id=marker,
                quantity="Demonstration only — no dose specified",
                dosage_instructions=DEMO_NOTICE,
                schedule_note="Illustrative times only; not a care instruction.",
                notes=DEMO_NOTICE,
            )
            db.session.add(plan)
            db.session.flush()
            counts["medication_plans"] += 1
        elif plan.patient_id != patient.id or plan.medicine_id != medicine.id:
            raise click.ClickException(
                f"Seed marker {marker} conflicts with an existing plan; no data was changed."
            )

        schedules = db.session.scalars(
            select(DoseSchedule).where(DoseSchedule.plan_id == plan.id)
        ).all()
        existing_keys = {(schedule.period, schedule.time) for schedule in schedules}
        for period, scheduled_time in _SCHEDULES:
            if (period, scheduled_time) in existing_keys:
                continue
            db.session.add(
                DoseSchedule(
                    plan_id=plan.id,
                    period=period,
                    time=scheduled_time,
                )
            )
            counts["dose_schedules"] += 1
        plans.append(plan)
    db.session.flush()
    return plans


def _seed_history(care_home, plans, counts):
    today = datetime.now(timezone.utc).date()
    for plan_index, plan in enumerate(plans):
        schedules = db.session.scalars(
            select(DoseSchedule)
            .where(DoseSchedule.plan_id == plan.id)
            .order_by(DoseSchedule.time)
        ).all()
        seeded_schedules = [
            schedule
            for schedule in schedules
            if (schedule.period, schedule.time) in _SEED_SCHEDULE_KEYS
        ]
        for schedule_index, schedule in enumerate(seeded_schedules):
            event = _single_or_none(
                select(MedicationEvent).where(
                    MedicationEvent.care_home_id == care_home.id,
                    MedicationEvent.medication_plan_id == plan.id,
                    MedicationEvent.dose_schedule_id == schedule.id,
                    MedicationEvent.source == _SEED_VERSION,
                ),
                f"{_SEED_VERSION} event for schedule {schedule.id}",
            )
            if event is None:
                status = _EVENT_STATUSES[schedule_index % len(_EVENT_STATUSES)]
                event_day = today - timedelta(days=1 if status != "Pending" else 0)
                event_time = datetime.combine(
                    event_day,
                    schedule.time,
                    tzinfo=timezone.utc,
                )
                event = MedicationEvent(
                    care_home_id=care_home.id,
                    medication_plan_id=plan.id,
                    dose_schedule_id=schedule.id,
                    patient_id=plan.patient_id,
                    medicine_id=plan.medicine_id,
                    patient_name=plan.patient.name,
                    medicine_name=plan.medicine.name,
                    scheduled_at=event_time,
                    period=schedule.period,
                    status=status,
                    source=_SEED_VERSION,
                )
                db.session.add(event)
                db.session.flush()
                counts["medication_events"] += 1

            if event.status == "Missed":
                continue
            delivery = db.session.scalar(
                select(Delivery).where(
                    Delivery.care_home_id == care_home.id,
                    Delivery.medication_event_id == event.id,
                )
            )
            if delivery is not None:
                continue

            delivered = event.status == "Delivered"
            in_progress = not delivered and plan_index % 2 == 1
            delivery = Delivery(
                care_home_id=care_home.id,
                medication_event_id=event.id,
                medication_plan_id=plan.id,
                patient_id=plan.patient_id,
                patient_name=event.patient_name,
                medicine_name=event.medicine_name,
                station=plan.patient.station,
                status=(
                    "Completed"
                    if delivered
                    else "In progress"
                    if in_progress
                    else "Scheduled"
                ),
                scheduled_at=event.scheduled_at,
                completed_at=event.scheduled_at if delivered else None,
            )
            db.session.add(delivery)
            counts["deliveries"] += 1


def seed_homely_demo_data():
    counts = {
        "patients": 0,
        "medicines": 0,
        "medication_plans": 0,
        "dose_schedules": 0,
        "medication_events": 0,
        "deliveries": 0,
        "activity_logs": 0,
    }
    _lock_seed_transaction()
    try:
        care_home = _homely_care_home()

        patients = _seed_patients(care_home, counts)
        medicines = _seed_medicines(care_home, counts)
        plans = _seed_plans(care_home, patients, medicines, counts)
        _seed_history(care_home, plans, counts)

        activity_log = db.session.scalar(
            select(ActivityLog).where(
                ActivityLog.care_home_id == care_home.id,
                ActivityLog.entity_type == "demo_seed",
                ActivityLog.entity_id == _SEED_VERSION,
            )
        )
        if activity_log is None:
            db.session.add(
                ActivityLog(
                    care_home_id=care_home.id,
                    action="seed_demo_data",
                    entity_type="demo_seed",
                    entity_id=_SEED_VERSION,
                    details={
                        "notice": DEMO_NOTICE,
                        "version": _SEED_VERSION,
                    },
                )
            )
            counts["activity_logs"] = 1

        db.session.commit()
    except click.ClickException:
        db.session.rollback()
        raise
    except SQLAlchemyError as error:
        db.session.rollback()
        raise click.ClickException(
            "Demo data conflicted with existing records; no changes were committed."
        ) from error
    except ValueError as error:
        db.session.rollback()
        raise click.ClickException(
            f"Demo data was invalid; no changes were committed: {error}"
        ) from error
    return counts
