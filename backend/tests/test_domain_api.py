import unittest
import uuid
from datetime import datetime, timezone

from flask import g, has_app_context
from flask.testing import FlaskClient

from app import create_app
from app.extensions import db
from app.models import (
    CareHome,
    Delivery,
    DoseSchedule,
    MedicationEvent,
    MedicationPlan,
    Medicine,
    Patient,
    User,
)


class IsolatedRequestTestClient(FlaskClient):
    def open(self, *args, **kwargs):
        if has_app_context():
            g.pop("csrf_token", None)
            g.pop("_current_user_loaded", None)
            g.pop("_current_user", None)
        return super().open(*args, **kwargs)


class DomainApiTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "APP_ENV": "testing",
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "SECRET_KEY": "domain-api-test-key-that-is-at-least-thirty-two",
                "CORS_ALLOWED_ORIGINS": ["https://frontend.example"],
                "RATELIMIT_STORAGE_URI": "memory://",
                "RATELIMIT_KEY_PREFIX": str(uuid.uuid4()),
            }
        )
        self.app.test_client_class = IsolatedRequestTestClient
        self.client = self.app.test_client()
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()

        suffix = uuid.uuid4().hex[:8]
        self.home = CareHome(name="Willow House", slug=f"willow-{suffix}")
        self.other_home = CareHome(name="Oak House", slug=f"oak-{suffix}")
        db.session.add_all((self.home, self.other_home))
        db.session.flush()
        self.admin = self.create_user(self.home, "admin", "administrator")
        self.worker = self.create_user(self.home, "worker", "healthcare_worker")
        self.viewer = self.create_user(self.home, "viewer", "viewer")
        self.other_worker = self.create_user(
            self.other_home,
            f"other-{suffix}@example.com",
            "healthcare_worker",
        )
        self.patient = self.create_patient(self.home, "Margaret Wilson")
        self.other_patient = self.create_patient(self.other_home, "Other Patient")
        self.medicine = self.create_medicine(self.home, "MED-100", "Amlodipine")
        self.other_medicine = self.create_medicine(
            self.other_home,
            "MED-100",
            "Other Medicine",
        )
        db.session.commit()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def create_user(self, care_home, label, role):
        email = label if "@" in label else f"{label}@example.com"
        user = User(
            care_home_id=care_home.id,
            name=label.title(),
            email=email,
            role=role,
        )
        user.set_password("a-strong-password-123")
        db.session.add(user)
        db.session.flush()
        return user

    def create_patient(self, care_home, name):
        patient = Patient(care_home_id=care_home.id, name=name, age=82)
        db.session.add(patient)
        db.session.flush()
        return patient

    def create_medicine(self, care_home, code, name):
        medicine = Medicine(
            care_home_id=care_home.id,
            medicine_code=code,
            name=name,
        )
        db.session.add(medicine)
        db.session.flush()
        return medicine

    def create_plan(self, patient=None, medicine=None, schedules=()):
        plan = MedicationPlan(
            care_home_id=self.home.id,
            patient_id=(patient or self.patient).id,
            medicine_id=(medicine or self.medicine).id,
            quantity="1 tablet",
            dosage_instructions="As prescribed",
        )
        db.session.add(plan)
        db.session.flush()
        for period, scheduled_time in schedules:
            db.session.add(
                DoseSchedule(
                    plan_id=plan.id,
                    period=period,
                    time=scheduled_time,
                )
            )
        db.session.commit()
        return plan

    def create_event(self, plan=None, schedule=None, patient=None, medicine=None):
        patient = patient or self.patient
        medicine = medicine or self.medicine
        event = MedicationEvent(
            care_home_id=patient.care_home_id,
            medication_plan_id=plan.id if plan else None,
            dose_schedule_id=schedule.id if schedule else None,
            patient_id=patient.id,
            medicine_id=medicine.id,
            patient_name=patient.name,
            medicine_name=medicine.name,
            scheduled_at=datetime.now(timezone.utc),
        )
        db.session.add(event)
        db.session.commit()
        return event

    def create_delivery(self, status="Scheduled", event=None):
        delivery = Delivery(
            care_home_id=self.home.id,
            medication_event_id=event.id if event else None,
            medication_plan_id=event.medication_plan_id if event else None,
            patient_id=event.patient_id if event else None,
            patient_name=event.patient_name if event else None,
            medicine_name=event.medicine_name if event else None,
            scheduled_at=datetime.now(timezone.utc),
            status=status,
        )
        db.session.add(delivery)
        db.session.commit()
        return delivery

    def csrf_token(self):
        response = self.client.get("/api/auth/csrf")
        self.assertEqual(response.status_code, 200)
        return response.get_json()["csrf_token"]

    def login_as(self, user):
        response = self.client.post(
            "/api/auth/login",
            json={
                "email": user.email,
                "password": "a-strong-password-123",
            },
            headers={"X-CSRFToken": self.csrf_token()},
        )
        self.assertEqual(response.status_code, 200)

    def request_json(self, method, path, payload=None, csrf=True):
        headers = {}
        if method in {"POST", "PATCH"} and csrf:
            headers["X-CSRFToken"] = self.csrf_token()
        return self.client.open(
            path,
            method=method,
            json=payload,
            headers=headers,
        )

    def test_authentication_is_required_for_domain_routes(self):
        for method, path in (
            ("GET", "/api/patients"),
            ("GET", "/api/medicines"),
            ("GET", "/api/medication-plans"),
            ("GET", "/api/medication-events"),
            ("GET", "/api/deliveries"),
            ("POST", "/api/patients"),
            ("POST", "/api/medication-events"),
            ("POST", "/api/deliveries"),
        ):
            with self.subTest(method=method, path=path):
                response = self.request_json(method, path, {})
                self.assertEqual(response.status_code, 401)
                self.assertTrue(response.is_json)

    def test_patient_crud_is_scoped_to_the_current_care_home(self):
        self.login_as(self.worker)
        created = self.request_json(
            "POST",
            "/api/patients",
            {
                "name": "  Ada Resident  ",
                "age": 91,
                "room": "B-12",
                "bed_number": "02",
                "station": "Station 02",
                "medication_status": "Needs review",
            },
        )
        self.assertEqual(created.status_code, 201)
        patient = created.get_json()["patient"]
        self.assertEqual(patient["name"], "Ada Resident")
        self.assertEqual(patient["medication_status"], "Needs review")
        self.assertNotIn("care_home_id", patient)

        listed = self.client.get("/api/patients")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.headers.get("Cache-Control"), "no-store")
        patient_ids = {item["id"] for item in listed.get_json()["patients"]}
        self.assertIn(patient["id"], patient_ids)
        self.assertNotIn(str(self.other_patient.id), patient_ids)

        retrieved = self.client.get(f"/api/patients/{patient['id']}")
        self.assertEqual(retrieved.status_code, 200)
        updated = self.request_json(
            "PATCH",
            f"/api/patients/{patient['id']}",
            {"room": "B-14"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["patient"]["room"], "B-14")

        deactivated = self.request_json(
            "POST",
            f"/api/patients/{patient['id']}/deactivate",
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.get_json()["patient"]["is_active"])
        self.assertIsNotNone(deactivated.get_json()["patient"]["deactivated_at"])

    def test_records_created_by_one_user_are_visible_to_another_same_home_user(self):
        self.login_as(self.worker)
        created = self.request_json(
            "POST",
            "/api/patients",
            {"name": "Shared resident", "age": 78},
        )
        self.assertEqual(created.status_code, 201)
        patient_id = created.get_json()["patient"]["id"]

        self.login_as(self.admin)
        listed = self.client.get("/api/patients")

        self.assertEqual(listed.status_code, 200)
        self.assertIn(
            patient_id,
            {patient["id"] for patient in listed.get_json()["patients"]},
        )

    def test_patient_validation_role_rules_and_cross_home_lookup(self):
        self.login_as(self.worker)
        for payload in (
            {},
            {"name": "Missing age"},
            {"name": "Bad age", "age": True},
            {"name": "Out of range", "age": 121},
            {"name": "Client home", "age": 80, "care_home_id": str(self.home.id)},
        ):
            with self.subTest(payload=payload):
                response = self.request_json("POST", "/api/patients", payload)
                self.assertEqual(response.status_code, 400)
                self.assertTrue(response.is_json)

        self.assertEqual(
            self.client.get(f"/api/patients/{self.other_patient.id}").status_code,
            404,
        )
        self.assertEqual(self.client.get("/api/patients").status_code, 200)
        self.assertEqual(self.client.get("/api/medicines").status_code, 200)
        self.login_as(self.viewer)
        self.assertEqual(self.client.get("/api/patients").status_code, 200)
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/patients",
                {"name": "Denied", "age": 70},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                "/api/medicines",
                {"medicine_code": "DENIED", "name": "Denied"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/patients/{self.patient.id}",
                {"name": ""},
            ).status_code,
            403,
        )

    def test_patient_rejects_bad_identifiers_and_empty_updates(self):
        self.login_as(self.worker)
        self.assertEqual(self.client.get("/api/patients/not-a-uuid").status_code, 400)
        response = self.request_json("PATCH", f"/api/patients/{self.patient.id}", {})
        self.assertEqual(response.status_code, 400)
        self.assertIn("field", response.get_json()["error"].lower())

    def test_medicine_crud_and_duplicate_code_handling(self):
        self.login_as(self.admin)
        created = self.request_json(
            "POST",
            "/api/medicines",
            {
                "medicine_code": "  med-201 ",
                "name": "  Metformin ",
                "description": "Tablet",
            },
        )
        self.assertEqual(created.status_code, 201)
        medicine = created.get_json()["medicine"]
        self.assertEqual(medicine["medicine_code"], "MED-201")
        self.assertEqual(medicine["name"], "Metformin")
        self.assertEqual(self.client.get("/api/medicines").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/medicines/{medicine['id']}").status_code,
            200,
        )

        duplicate = self.request_json(
            "POST",
            "/api/medicines",
            {"medicine_code": "med-100", "name": "Duplicate"},
        )
        self.assertEqual(duplicate.status_code, 409)

        updated = self.request_json(
            "PATCH",
            f"/api/medicines/{medicine['id']}",
            {"notes": "Store securely"},
        )
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.get_json()["medicine"]["notes"], "Store securely")
        deactivated = self.request_json(
            "POST",
            f"/api/medicines/{medicine['id']}/deactivate",
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.get_json()["medicine"]["is_active"])

    def test_medicine_validation_and_home_isolation(self):
        self.login_as(self.worker)
        for payload in (
            {},
            {"medicine_code": "ONLY-CODE"},
            {"name": "Only name"},
            {
                "medicine_code": "FOREIGN",
                "name": "Foreign home",
                "care_home_id": str(self.other_home.id),
            },
        ):
            with self.subTest(payload=payload):
                response = self.request_json("POST", "/api/medicines", payload)
                self.assertEqual(response.status_code, 400)

        self.assertEqual(
            self.client.get(f"/api/medicines/{self.other_medicine.id}").status_code,
            404,
        )
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/medicines/{self.medicine.id}",
                {"name": ""},
            ).status_code,
            400,
        )
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/medicines/{self.medicine.id}",
                {"medicine_code": "MED-100"},
            ).status_code,
            200,
        )

    def test_plan_crud_with_nested_dose_schedules(self):
        self.login_as(self.worker)
        created = self.request_json(
            "POST",
            "/api/medication-plans",
            {
                "patient_id": str(self.patient.id),
                "medicine_id": str(self.medicine.id),
                "quantity": "1 tablet",
                "schedule_note": "Take with food",
                "dose_schedules": [
                    {"period": "Morning", "time": "08:00"},
                    {"period": "Evening", "time": "20:30"},
                ],
            },
        )
        self.assertEqual(created.status_code, 201)
        plan = created.get_json()["medication_plan"]
        self.assertEqual(len(plan["dose_schedules"]), 2)
        self.assertEqual(plan["dose_schedules"][0]["time"], "08:00")
        self.assertEqual(self.client.get("/api/medication-plans").status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/medication-plans/{plan['id']}").status_code,
            200,
        )

        updated = self.request_json(
            "PATCH",
            f"/api/medication-plans/{plan['id']}",
            {
                "dosage_instructions": "As prescribed",
                "dose_schedules": [{"period": "Afternoon", "time": "13:15"}],
            },
        )
        self.assertEqual(updated.status_code, 200)
        updated_plan = updated.get_json()["medication_plan"]
        self.assertEqual(updated_plan["dosage_instructions"], "As prescribed")
        self.assertEqual(
            [(item["period"], item["time"]) for item in updated_plan["dose_schedules"]],
            [("Afternoon", "13:15")],
        )

        deactivated = self.request_json(
            "POST",
            f"/api/medication-plans/{plan['id']}/deactivate",
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertFalse(deactivated.get_json()["medication_plan"]["is_active"])

    def test_plan_validation_home_isolation_and_duplicate_schedules(self):
        self.login_as(self.worker)
        invalid_payloads = (
            ({}, 400),
            (
                {"patient_id": "not-a-uuid", "medicine_id": str(self.medicine.id)},
                400,
            ),
            (
                {
                    "patient_id": str(self.other_patient.id),
                    "medicine_id": str(self.medicine.id),
                },
                404,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.other_medicine.id),
                },
                404,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.medicine.id),
                    "dose_schedules": [
                        {"period": "Morning", "time": "08:00"},
                        {"period": "Morning", "time": "08:00"},
                    ],
                },
                400,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.medicine.id),
                    "dose_schedules": [{"period": "Night", "time": "25:00"}],
                },
                400,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.medicine.id),
                    "start_at": "2026-03-10T00:00:00Z",
                    "end_at": "2026-03-01T00:00:00Z",
                },
                400,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.medicine.id),
                    "start_at": "2026-03-10T00:00:00",
                },
                400,
            ),
            (
                {
                    "patient_id": str(self.patient.id),
                    "medicine_id": str(self.medicine.id),
                    "care_home_id": str(self.home.id),
                },
                400,
            ),
        )
        for payload, expected_status in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.request_json(
                    "POST",
                    "/api/medication-plans",
                    payload,
                )
                self.assertEqual(response.status_code, expected_status)
                self.assertTrue(response.is_json)

    def test_plan_history_and_referenced_schedules_are_preserved(self):
        self.login_as(self.worker)
        created = self.request_json(
            "POST",
            "/api/medication-plans",
            {
                "patient_id": str(self.patient.id),
                "medicine_id": str(self.medicine.id),
                "dose_schedules": [{"period": "Morning", "time": "08:00"}],
            },
        )
        plan_payload = created.get_json()["medication_plan"]
        schedule_id = plan_payload["dose_schedules"][0]["id"]
        schedule = db.session.get(DoseSchedule, uuid.UUID(schedule_id))
        plan = db.session.get(MedicationPlan, uuid.UUID(plan_payload["id"]))
        event = self.create_event(plan, schedule)

        changed_schedule = self.request_json(
            "PATCH",
            f"/api/medication-plans/{plan.id}",
            {"dose_schedules": [{"period": "Evening", "time": "20:00"}]},
        )
        self.assertEqual(changed_schedule.status_code, 409)
        self.assertIsNotNone(db.session.get(DoseSchedule, schedule.id))

        alternate_patient = self.create_patient(self.home, "Alternate Patient")
        db.session.commit()
        changed_links = self.request_json(
            "PATCH",
            f"/api/medication-plans/{plan.id}",
            {"patient_id": str(alternate_patient.id)},
        )
        self.assertEqual(changed_links.status_code, 409)
        persisted_event = db.session.get(MedicationEvent, event.id)
        self.assertEqual(persisted_event.patient_id, self.patient.id)

        delivery = self.create_delivery(event=event)
        self.assertEqual(
            self.request_json(
                "POST",
                f"/api/patients/{self.patient.id}/deactivate",
            ).status_code,
            200,
        )
        self.assertEqual(
            self.request_json(
                "POST",
                f"/api/medicines/{self.medicine.id}/deactivate",
            ).status_code,
            200,
        )
        deactivated = self.request_json(
            "POST",
            f"/api/medication-plans/{plan.id}/deactivate",
        )
        self.assertEqual(deactivated.status_code, 200)
        self.assertIsNotNone(db.session.get(MedicationEvent, event.id))
        self.assertIsNotNone(db.session.get(Delivery, delivery.id))
        self.assertIsNotNone(db.session.get(DoseSchedule, schedule.id))

    def test_viewer_can_read_plans_but_cannot_write_them(self):
        self.create_plan()
        self.login_as(self.viewer)
        self.assertEqual(self.client.get("/api/medication-plans").status_code, 200)
        response = self.request_json(
            "POST",
            "/api/medication-plans",
            {
                "patient_id": str(self.patient.id),
                "medicine_id": str(self.medicine.id),
            },
        )
        self.assertEqual(response.status_code, 403)

    def test_medication_event_history_updates_do_not_create_confirmations(self):
        event = self.create_event()
        self.login_as(self.worker)
        listed = self.client.get("/api/medication-events")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            listed.get_json()["medication_events"][0]["id"],
            str(event.id),
        )
        self.assertEqual(
            self.client.get(f"/api/medication-events/{event.id}").status_code,
            200,
        )

        updated = self.request_json(
            "PATCH",
            f"/api/medication-events/{event.id}/status",
            {"status": "Delivered"},
        )
        self.assertEqual(updated.status_code, 200)
        payload = updated.get_json()["medication_event"]
        self.assertEqual(payload["status"], "Delivered")
        self.assertIsNotNone(payload["status_updated_at"])
        self.assertIsNone(payload["confirmation_method"])
        self.assertIsNone(payload["confirmed_at"])

    def test_medication_event_invalid_status_viewer_and_cross_home_are_rejected(self):
        event = self.create_event()
        other_event = self.create_event(
            patient=self.other_patient,
            medicine=self.other_medicine,
        )
        self.login_as(self.worker)
        invalid = self.request_json(
            "PATCH",
            f"/api/medication-events/{event.id}/status",
            {"status": "Completed"},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/medication-events/{other_event.id}").status_code,
            404,
        )
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/medication-events/{event.id}/status",
                {},
            ).status_code,
            400,
        )

        self.login_as(self.viewer)
        self.assertEqual(
            self.client.get("/api/medication-events").status_code,
            403,
        )
        denied = self.request_json(
            "PATCH",
            f"/api/medication-events/{event.id}/status",
            {"status": "Missed"},
        )
        self.assertEqual(denied.status_code, 403)

    def test_medication_event_creation_uses_plan_snapshot_and_never_confirms_delivery(self):
        plan = self.create_plan(schedules=(("Morning", datetime.now().time().replace(second=0, microsecond=0)),))
        schedule = plan.dose_schedules[0]
        self.login_as(self.worker)
        response = self.request_json(
            "POST",
            "/api/medication-events",
            {
                "medication_plan_id": str(plan.id),
                "dose_schedule_id": str(schedule.id),
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        self.assertEqual(response.status_code, 201, response.get_json())
        payload = response.get_json()["medication_event"]
        event = db.session.get(MedicationEvent, uuid.UUID(payload["id"]))
        self.assertEqual(event.care_home_id, self.home.id)
        self.assertEqual(event.patient_id, self.patient.id)
        self.assertEqual(event.medicine_id, self.medicine.id)
        self.assertEqual(payload["patient_name"], self.patient.name)
        self.assertEqual(payload["medicine_name"], self.medicine.name)
        self.assertEqual(payload["period"], "Morning")
        self.assertEqual(payload["status"], "Scheduled")
        self.assertEqual(payload["source"], "manual")
        self.assertIsNone(payload["confirmation_method"])
        self.assertIsNone(payload["confirmed_at"])

    def test_medication_event_creation_validates_schedule_home_and_permissions(self):
        plan = self.create_plan(schedules=(("Morning", datetime.now().time().replace(second=0, microsecond=0)),))
        other_plan = MedicationPlan(
            care_home_id=self.other_home.id,
            patient_id=self.other_patient.id,
            medicine_id=self.other_medicine.id,
        )
        db.session.add(other_plan)
        db.session.flush()
        other_schedule = DoseSchedule(
            plan_id=other_plan.id,
            period="Morning",
            time=datetime.now().time().replace(second=0, microsecond=0),
        )
        db.session.add(other_schedule)
        db.session.commit()
        self.login_as(self.worker)

        missing = self.request_json(
            "POST",
            "/api/medication-events",
            {"medication_plan_id": str(plan.id)},
        )
        self.assertEqual(missing.status_code, 400)
        invalid_schedule = self.request_json(
            "POST",
            "/api/medication-events",
            {
                "medication_plan_id": str(plan.id),
                "dose_schedule_id": str(other_schedule.id),
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.assertEqual(invalid_schedule.status_code, 400)
        cross_home = self.request_json(
            "POST",
            "/api/medication-events",
            {
                "medication_plan_id": str(other_plan.id),
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.assertEqual(cross_home.status_code, 404)

        self.login_as(self.viewer)
        denied = self.request_json(
            "POST",
            "/api/medication-events",
            {
                "medication_plan_id": str(plan.id),
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )
        self.assertEqual(denied.status_code, 403)

    def test_delivery_status_updates_do_not_change_medication_event(self):
        event = self.create_event()
        delivery = self.create_delivery(event=event)
        self.login_as(self.worker)
        listed = self.client.get("/api/deliveries")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            self.client.get(f"/api/deliveries/{delivery.id}").status_code,
            200,
        )

        updated = self.request_json(
            "PATCH",
            f"/api/deliveries/{delivery.id}/status",
            {"status": "Completed"},
        )
        self.assertEqual(updated.status_code, 200)
        payload = updated.get_json()["delivery"]
        self.assertEqual(payload["status"], "Completed")
        self.assertIsNotNone(payload["completed_at"])
        self.assertIsNone(payload["confirmation_method"])
        self.assertEqual(db.session.get(MedicationEvent, event.id).status, "Scheduled")

        reverted = self.request_json(
            "PATCH",
            f"/api/deliveries/{delivery.id}/status",
            {"status": "In progress"},
        )
        self.assertEqual(reverted.status_code, 200)
        self.assertIsNone(reverted.get_json()["delivery"]["completed_at"])

    def test_delivery_validation_viewer_access_and_home_isolation(self):
        delivery = self.create_delivery()
        other_delivery = Delivery(
            care_home_id=self.other_home.id,
            scheduled_at=datetime.now(timezone.utc),
        )
        db.session.add(other_delivery)
        db.session.commit()
        self.login_as(self.worker)
        invalid = self.request_json(
            "PATCH",
            f"/api/deliveries/{delivery.id}/status",
            {"status": "Delivered"},
        )
        self.assertEqual(invalid.status_code, 400)
        self.assertEqual(
            self.client.get(f"/api/deliveries/{other_delivery.id}").status_code,
            404,
        )
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/deliveries/{delivery.id}/status",
                {},
            ).status_code,
            400,
        )

        self.login_as(self.viewer)
        self.assertEqual(self.client.get("/api/deliveries").status_code, 200)
        self.assertEqual(
            self.request_json(
                "PATCH",
                f"/api/deliveries/{delivery.id}/status",
                {"status": "In progress"},
            ).status_code,
            403,
        )

    def test_delivery_creation_is_scheduled_and_does_not_confirm_or_duplicate(self):
        event = self.create_event()
        self.login_as(self.worker)
        response = self.request_json(
            "POST",
            "/api/deliveries",
            {
                "medication_event_id": str(event.id),
                "station": "Station 04",
                "scheduled_at": datetime.now(timezone.utc).isoformat(),
            },
        )

        self.assertEqual(response.status_code, 201, response.get_json())
        payload = response.get_json()["delivery"]
        delivery = db.session.get(Delivery, uuid.UUID(payload["id"]))
        self.assertEqual(delivery.care_home_id, self.home.id)
        self.assertEqual(delivery.medication_event_id, event.id)
        self.assertEqual(delivery.patient_id, event.patient_id)
        self.assertEqual(payload["patient_name"], event.patient_name)
        self.assertEqual(payload["medicine_name"], event.medicine_name)
        self.assertEqual(payload["station"], "Station 04")
        self.assertEqual(payload["status"], "Scheduled")
        self.assertIsNone(payload["completed_at"])
        self.assertIsNone(payload["confirmation_method"])
        self.assertIsNone(payload["confirmed_at"])
        self.assertEqual(db.session.get(MedicationEvent, event.id).status, "Scheduled")

        duplicate = self.request_json(
            "POST",
            "/api/deliveries",
            {"medication_event_id": str(event.id)},
        )
        self.assertEqual(duplicate.status_code, 409)

    def test_delivery_creation_requires_authentication_and_is_care_home_scoped(self):
        event = self.create_event()
        other_event = self.create_event(
            patient=self.other_patient,
            medicine=self.other_medicine,
        )
        unauthenticated = self.request_json(
            "POST",
            "/api/deliveries",
            {"medication_event_id": str(event.id)},
        )
        self.assertEqual(unauthenticated.status_code, 401)

        self.login_as(self.worker)
        cross_home = self.request_json(
            "POST",
            "/api/deliveries",
            {"medication_event_id": str(other_event.id)},
        )
        self.assertEqual(cross_home.status_code, 404)

        self.login_as(self.viewer)
        denied = self.request_json(
            "POST",
            "/api/deliveries",
            {"medication_event_id": str(event.id)},
        )
        self.assertEqual(denied.status_code, 403)

    def test_domain_mutations_require_csrf(self):
        self.login_as(self.worker)
        response = self.request_json(
            "POST",
            "/api/patients",
            {"name": "No CSRF", "age": 72},
            csrf=False,
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.get_json()["error"], "CSRF validation failed.")


if __name__ == "__main__":
    unittest.main()
