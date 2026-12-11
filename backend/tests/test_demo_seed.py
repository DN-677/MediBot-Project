import unittest
import uuid

from sqlalchemy import func, select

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


class DemoSeedTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "APP_ENV": "testing",
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "SECRET_KEY": "demo-seed-test-key-that-is-at-least-thirty-two",
                "CORS_ALLOWED_ORIGINS": ["https://frontend.example"],
                "RATELIMIT_STORAGE_URI": "memory://",
            }
        )
        self.context = self.app.app_context()
        self.context.push()
        db.create_all()

        suffix = uuid.uuid4().hex[:8]
        self.home = CareHome(name="Homely", slug=f"homely-{suffix}")
        self.other_home = CareHome(name="Another Home", slug=f"another-{suffix}")
        db.session.add_all((self.home, self.other_home))
        db.session.flush()
        self.admin = User(
            care_home_id=self.home.id,
            name="Existing Administrator",
            email=f"admin-{suffix}@example.test",
            role="administrator",
        )
        self.admin.set_password("unchanged-admin-password")
        self.existing_patient = Patient(
            care_home_id=self.home.id,
            legacy_id="existing-patient",
            name="Existing resident",
            age=80,
            room="Z-01",
            bed_number="99",
        )
        self.existing_medicine = Medicine(
            care_home_id=self.home.id,
            legacy_id="existing-medicine",
            medicine_code="EXIST-01",
            name="Existing medicine",
        )
        db.session.add_all(
            (self.admin, self.existing_patient, self.existing_medicine)
        )
        db.session.commit()
        self.original_password_hash = self.admin.password_hash

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def invoke_seed(self):
        return self.app.test_cli_runner().invoke(args=["seed-demo-data"])

    def test_seed_is_idempotent_and_preserves_existing_accounts_and_records(self):
        first = self.invoke_seed()
        self.assertEqual(first.exit_code, 0, first.output)
        self.assertIn("fictional demonstration only", first.output.lower())

        self.assertEqual(
            db.session.scalar(
                select(func.count(Patient.id)).where(
                    Patient.care_home_id == self.home.id
                )
            ),
            11,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(Medicine.id)).where(
                    Medicine.care_home_id == self.home.id
                )
            ),
            11,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(MedicationPlan.id)).where(
                    MedicationPlan.care_home_id == self.home.id
                )
            ),
            10,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(DoseSchedule.id)).join(MedicationPlan).where(
                    MedicationPlan.care_home_id == self.home.id
                )
            ),
            30,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(MedicationEvent.id)).where(
                    MedicationEvent.care_home_id == self.home.id
                )
            ),
            30,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(Delivery.id)).where(
                    Delivery.care_home_id == self.home.id
                )
            ),
            20,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(ActivityLog.id)).where(
                    ActivityLog.care_home_id == self.home.id
                )
            ),
            1,
        )
        self.assertEqual(db.session.scalar(select(func.count(CareHome.id))), 2)

        second = self.invoke_seed()
        self.assertEqual(second.exit_code, 0, second.output)
        self.assertIn("0 patients", second.output)
        self.assertEqual(
            db.session.scalar(
                select(func.count(Patient.id)).where(
                    Patient.care_home_id == self.home.id
                )
            ),
            11,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(Delivery.id)).where(
                    Delivery.care_home_id == self.home.id
                )
            ),
            20,
        )

        db.session.refresh(self.admin)
        db.session.refresh(self.existing_patient)
        db.session.refresh(self.existing_medicine)
        self.assertEqual(self.admin.password_hash, self.original_password_hash)
        self.assertTrue(self.admin.check_password("unchanged-admin-password"))
        self.assertEqual(self.existing_patient.name, "Existing resident")
        self.assertEqual(self.existing_medicine.name, "Existing medicine")
        self.assertEqual(
            db.session.scalar(select(func.count(User.id)).where(User.care_home_id == self.home.id)),
            1,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(Patient.id)).where(
                    Patient.care_home_id == self.other_home.id
                )
            ),
            0,
        )

        events = db.session.scalars(
            select(MedicationEvent).where(
                MedicationEvent.care_home_id == self.home.id
            )
        ).all()
        self.assertEqual(
            {event.status for event in events},
            {"Delivered", "Pending", "Missed"},
        )
        self.assertTrue(
            all(
                event.confirmation_method is None
                and event.confirmed_at is None
                and event.care_home_id == self.home.id
                for event in events
            )
        )
        deliveries = db.session.scalars(
            select(Delivery).where(Delivery.care_home_id == self.home.id)
        ).all()
        self.assertEqual(
            {delivery.status for delivery in deliveries},
            {"Scheduled", "In progress", "Completed"},
        )
        self.assertTrue(
            all(
                delivery.confirmation_method is None
                and delivery.confirmed_at is None
                for delivery in deliveries
            )
        )

    def test_seed_refuses_missing_homely_without_creating_a_home(self):
        self.home.name = "Renamed Home"
        self.home.slug = "renamed-home"
        db.session.commit()

        result = self.invoke_seed()

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("no care home was created", result.output)
        self.assertEqual(db.session.scalar(select(func.count(CareHome.id))), 2)
        self.assertEqual(db.session.scalar(select(func.count(Patient.id))), 1)

    def test_seed_conflict_rolls_back_without_overwriting_existing_data(self):
        conflict = Medicine(
            care_home_id=self.home.id,
            medicine_code="DEMO-IN-01",
            name="Existing conflicting medicine",
        )
        db.session.add(conflict)
        db.session.commit()

        result = self.invoke_seed()

        self.assertNotEqual(result.exit_code, 0)
        self.assertIn("conflicts with an existing record", result.output)
        self.assertEqual(
            db.session.scalar(
                select(func.count(Patient.id)).where(
                    Patient.care_home_id == self.home.id
                )
            ),
            1,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(Medicine.id)).where(
                    Medicine.care_home_id == self.home.id
                )
            ),
            2,
        )
        self.assertEqual(
            db.session.scalar(
                select(func.count(MedicationPlan.id)).where(
                    MedicationPlan.care_home_id == self.home.id
                )
            ),
            0,
        )


if __name__ == "__main__":
    unittest.main()
