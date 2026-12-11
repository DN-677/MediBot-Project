import unittest
from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import (
    ActivityLog,
    CareHome,
    Delivery,
    DoseSchedule,
    MedicationEvent,
    MedicationPlan,
    Medicine,
    Patient,
    User,
)


class HistoryModelTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
            }
        )
        self.app_context = self.app.app_context()
        self.app_context.push()
        db.create_all()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.app_context.pop()

    def create_care_home(self, slug="willow-creek"):
        care_home = CareHome(name=slug.replace("-", " ").title(), slug=slug)
        db.session.add(care_home)
        db.session.commit()
        return care_home

    def create_user(self, care_home, email="worker@example.com"):
        user = User(
            care_home_id=care_home.id,
            name="Care Worker",
            email=email,
            role="healthcare_worker",
        )
        user.set_password("care-worker-password")
        db.session.add(user)
        db.session.commit()
        return user

    def create_patient(self, care_home, name="Margaret Wilson"):
        patient = Patient(care_home_id=care_home.id, name=name, age=82)
        db.session.add(patient)
        db.session.commit()
        return patient

    def create_medicine(self, care_home, code="MED-2001"):
        medicine = Medicine(
            care_home_id=care_home.id,
            medicine_code=code,
            name="Amlodipine",
        )
        db.session.add(medicine)
        db.session.commit()
        return medicine

    def create_plan(self, care_home, patient, medicine):
        plan = MedicationPlan(
            care_home_id=care_home.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        db.session.add(plan)
        db.session.commit()
        return plan

    def build_event(
        self,
        care_home,
        patient,
        medicine,
        plan=None,
        dose_schedule=None,
        **overrides,
    ):
        values = {
            "care_home_id": care_home.id,
            "medication_plan_id": plan.id if plan else None,
            "dose_schedule_id": dose_schedule.id if dose_schedule else None,
            "patient_id": patient.id,
            "medicine_id": medicine.id,
            "patient_name": patient.name,
            "medicine_name": medicine.name,
            "scheduled_at": datetime.now(timezone.utc),
        }
        values.update(overrides)
        return MedicationEvent(**values)

    def build_delivery(self, care_home, **overrides):
        values = {
            "care_home_id": care_home.id,
            "scheduled_at": datetime.now(timezone.utc),
        }
        values.update(overrides)
        return Delivery(**values)

    def test_medication_event_creation_and_relationships(self):
        care_home = self.create_care_home()
        user = self.create_user(care_home)
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        dose = DoseSchedule(plan_id=plan.id, period="Morning", time=datetime.min.time())
        db.session.add(dose)
        db.session.commit()
        event = self.build_event(
            care_home,
            patient,
            medicine,
            plan,
            dose,
            confirmed_by_user_id=user.id,
            confirmation_method="manual",
            confirmed_at=datetime.now(timezone.utc),
            status_updated_at=datetime.now(timezone.utc),
            period="Morning",
            source="schedule",
        )
        db.session.add(event)
        db.session.commit()

        self.assertEqual(event.care_home, care_home)
        self.assertEqual(event.medication_plan, plan)
        self.assertEqual(event.dose_schedule, dose)
        self.assertEqual(event.patient, patient)
        self.assertEqual(event.medicine, medicine)
        self.assertEqual(event.confirmed_by_user, user)
        self.assertIn(event, care_home.medication_events)
        self.assertEqual(event.status, "Scheduled")
        self.assertEqual(event.scheduled_at.utcoffset().total_seconds(), 0)

    def test_medication_event_status_values(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        event = self.build_event(
            care_home,
            patient,
            medicine,
            status="Scheduled",
        )

        for status in ("Scheduled", "Pending", "Delivered", "Missed"):
            with self.subTest(status=status):
                event.status = status
                self.assertEqual(event.status, status)

        with self.assertRaises(ValueError):
            event.status = "Completed"

    def test_delivery_creation_and_relationships(self):
        care_home = self.create_care_home()
        user = self.create_user(care_home)
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        event = self.build_event(care_home, patient, medicine, plan)
        db.session.add(event)
        db.session.commit()
        delivery = self.build_delivery(
            care_home,
            medication_event_id=event.id,
            medication_plan_id=plan.id,
            patient_id=patient.id,
            patient_name=patient.name,
            medicine_name=medicine.name,
            station="Station 01",
            status="Completed",
            confirmed_by_user_id=user.id,
            confirmation_method="manual",
            confirmed_at=datetime.now(timezone.utc),
            completed_at=datetime.now(timezone.utc),
        )
        db.session.add(delivery)
        db.session.commit()

        self.assertEqual(delivery.care_home, care_home)
        self.assertEqual(delivery.medication_event, event)
        self.assertEqual(delivery.medication_plan, plan)
        self.assertEqual(delivery.patient, patient)
        self.assertEqual(delivery.confirmed_by_user, user)
        self.assertIn(delivery, care_home.deliveries)
        self.assertEqual(delivery.status, "Completed")

    def test_delivery_status_values(self):
        care_home = self.create_care_home()
        delivery = self.build_delivery(care_home)

        for status in ("Scheduled", "In progress", "Completed"):
            with self.subTest(status=status):
                delivery.status = status
                self.assertEqual(delivery.status, status)

        with self.assertRaises(ValueError):
            delivery.status = "Delivered"

    def test_confirmation_methods_are_limited_and_not_automatically_set(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        event = self.build_event(
            care_home,
            patient,
            medicine,
            status="Scheduled",
        )
        delivery = self.build_delivery(care_home, status="Completed")

        self.assertIsNone(event.confirmation_method)
        self.assertIsNone(delivery.confirmation_method)
        for record in (event, delivery):
            for method in ("manual", "robot"):
                with self.subTest(record=type(record).__name__, method=method):
                    record.confirmation_method = method
                    self.assertEqual(record.confirmation_method, method)
            with self.assertRaises(ValueError):
                record.confirmation_method = "automatic"
        self.assertEqual(event.status, "Scheduled")

    def test_activity_log_creation_and_relationships(self):
        care_home = self.create_care_home()
        user = self.create_user(care_home)
        log = ActivityLog(
            care_home_id=care_home.id,
            user_id=user.id,
            action=" Updated patient ",
            entity_type="Patient",
            entity_id=str(uuid4()),
            details={"field": "room", "previous": "A-12"},
        )
        db.session.add(log)
        db.session.commit()

        self.assertEqual(log.action, "Updated patient")
        self.assertEqual(log.care_home, care_home)
        self.assertEqual(log.user, user)
        self.assertIn(log, care_home.activity_logs)
        self.assertIn(log, user.activity_logs)
        self.assertIsNotNone(log.created_at.utcoffset())

    def test_nullable_references_and_optional_fields(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        event = self.build_event(care_home, patient, medicine)
        delivery = self.build_delivery(care_home)
        log = ActivityLog(care_home_id=care_home.id, action="System event")
        db.session.add_all((event, delivery, log))
        db.session.commit()

        self.assertIsNone(event.medication_plan_id)
        self.assertIsNone(event.dose_schedule_id)
        self.assertIsNone(event.period)
        self.assertIsNone(event.source)
        self.assertIsNone(event.confirmed_by_user_id)
        self.assertIsNone(delivery.medication_event_id)
        self.assertIsNone(delivery.medication_plan_id)
        self.assertIsNone(delivery.patient_id)
        self.assertIsNone(delivery.patient_name)
        self.assertIsNone(delivery.medicine_name)
        self.assertIsNone(delivery.station)
        self.assertIsNone(delivery.completed_at)
        self.assertIsNone(delivery.confirmed_by_user_id)
        self.assertIsNone(log.user_id)
        self.assertIsNone(log.entity_type)
        self.assertIsNone(log.entity_id)
        self.assertIsNone(log.details)

    def test_event_rejects_cross_home_patient_and_plan_links(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")
        patient = self.create_patient(second_home)
        medicine = self.create_medicine(first_home)
        plan = self.create_plan(first_home, self.create_patient(first_home), medicine)

        invalid_events = (
            self.build_event(first_home, patient, medicine),
            self.build_event(
                first_home,
                self.create_patient(first_home),
                medicine,
                self.create_plan(second_home, patient, self.create_medicine(second_home)),
            ),
        )
        for event in invalid_events:
            with self.subTest(event=event):
                db.session.add(event)
                with self.assertRaises(IntegrityError):
                    db.session.commit()
                db.session.rollback()

        self.assertIsNotNone(db.session.get(MedicationPlan, plan.id))

    def test_event_rejects_dose_schedule_from_another_plan(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        first_plan = self.create_plan(care_home, patient, medicine)
        second_plan = self.create_plan(care_home, patient, medicine)
        foreign_dose = DoseSchedule(
            plan_id=second_plan.id,
            period="Evening",
            time=datetime.min.time(),
        )
        db.session.add(foreign_dose)
        db.session.commit()
        event = self.build_event(
            care_home,
            patient,
            medicine,
            first_plan,
            foreign_dose,
        )
        db.session.add(event)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_delivery_rejects_cross_home_references(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")
        patient = self.create_patient(second_home)
        medicine = self.create_medicine(second_home)
        event = self.build_event(second_home, patient, medicine)
        db.session.add(event)
        db.session.commit()
        delivery = self.build_delivery(
            first_home,
            medication_event_id=event.id,
        )
        db.session.add(delivery)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_activity_log_rejects_user_from_another_home(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")
        user = self.create_user(second_home)
        log = ActivityLog(
            care_home_id=first_home.id,
            user_id=user.id,
            action="Cross-home action",
        )
        db.session.add(log)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_history_is_preserved_when_related_records_are_deactivated(self):
        care_home = self.create_care_home()
        user = self.create_user(care_home)
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        event = self.build_event(care_home, patient, medicine, plan)
        db.session.add(event)
        db.session.commit()
        delivery = self.build_delivery(
            care_home,
            medication_event_id=event.id,
            medication_plan_id=plan.id,
            patient_id=patient.id,
        )
        log = ActivityLog(
            care_home_id=care_home.id,
            user_id=user.id,
            action="Recorded delivery",
        )
        db.session.add_all((delivery, log))
        db.session.commit()

        patient.deactivate()
        medicine.deactivate()
        plan.deactivate()
        user.is_active = False
        db.session.commit()

        self.assertIsNotNone(db.session.get(MedicationEvent, event.id))
        self.assertIsNotNone(db.session.get(Delivery, delivery.id))
        self.assertIsNotNone(db.session.get(ActivityLog, log.id))

    def test_referenced_patient_cannot_be_hard_deleted(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        event = self.build_event(care_home, patient, medicine)
        db.session.add(event)
        db.session.commit()

        db.session.delete(patient)
        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()
        self.assertIsNotNone(db.session.get(Patient, patient.id))
        self.assertIsNotNone(db.session.get(MedicationEvent, event.id))


if __name__ == "__main__":
    unittest.main()
