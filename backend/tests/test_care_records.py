import unittest
from datetime import time
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import (
    CareHome,
    DoseSchedule,
    Medicine,
    MedicationPlan,
    Patient,
)


class CareRecordModelTests(unittest.TestCase):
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

    def create_patient(self, care_home, age=82, name="Margaret Wilson"):
        patient = Patient(
            care_home_id=care_home.id,
            name=name,
            age=age,
        )
        db.session.add(patient)
        db.session.commit()
        return patient

    def create_medicine(self, care_home, code="MED-2001", name="Amlodipine"):
        medicine = Medicine(
            care_home_id=care_home.id,
            medicine_code=code,
            name=name,
        )
        db.session.add(medicine)
        db.session.commit()
        return medicine

    def create_plan(self, care_home, patient, medicine):
        plan = MedicationPlan(
            care_home_id=care_home.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
            quantity="1 tablet",
            dosage_instructions="As prescribed",
        )
        db.session.add(plan)
        db.session.commit()
        return plan

    def test_patient_creation_and_age_boundaries(self):
        care_home = self.create_care_home()

        youngest = self.create_patient(care_home, age=0, name="Youngest")
        oldest = self.create_patient(care_home, age=120, name="Oldest")

        self.assertEqual(youngest.age, 0)
        self.assertEqual(oldest.age, 120)
        self.assertTrue(youngest.is_active)
        self.assertIsNone(youngest.medication_status)

    def test_patient_rejects_age_outside_range(self):
        care_home = self.create_care_home()

        for age in (-1, 121):
            with self.subTest(age=age):
                with self.assertRaises(ValueError):
                    Patient(
                        care_home_id=care_home.id,
                        name="Invalid Age",
                        age=age,
                    )

    def test_patient_requires_existing_care_home(self):
        patient = Patient(
            care_home_id=uuid4(),
            name="Unlinked Patient",
            age=82,
        )
        db.session.add(patient)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_medicine_creation_and_care_home_relationship(self):
        care_home = self.create_care_home()
        medicine = self.create_medicine(care_home, code="med-abc")

        self.assertEqual(medicine.medicine_code, "MED-ABC")
        self.assertEqual(medicine.care_home, care_home)
        self.assertIn(medicine, care_home.medicines)
        self.assertTrue(medicine.is_active)

    def test_medicine_code_must_be_unique_within_care_home(self):
        care_home = self.create_care_home()
        self.create_medicine(care_home, code="MED-ABC", name="First")
        duplicate = Medicine(
            care_home_id=care_home.id,
            medicine_code="med-abc",
            name="Duplicate",
        )
        db.session.add(duplicate)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_medicine_code_can_be_reused_in_another_care_home(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")

        first = self.create_medicine(first_home, code="MED-ABC")
        second = self.create_medicine(second_home, code="MED-ABC")

        self.assertNotEqual(first.id, second.id)
        self.assertEqual(first.medicine_code, second.medicine_code)

    def test_medication_plan_relationships_and_dose_schedule(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        dose = DoseSchedule(
            plan_id=plan.id,
            period="Morning",
            time=time(8, 0),
        )
        db.session.add(dose)
        db.session.commit()

        self.assertEqual(plan.patient, patient)
        self.assertEqual(plan.medicine, medicine)
        self.assertIn(plan, patient.medication_plans)
        self.assertIn(plan, medicine.medication_plans)
        self.assertIn(plan, care_home.medication_plans)
        self.assertEqual(plan.dose_schedules, [dose])
        self.assertEqual(dose.medication_plan, plan)

    def test_dose_schedule_rejects_duplicate_plan_period_and_time(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        db.session.add(
            DoseSchedule(plan_id=plan.id, period="Morning", time=time(8, 0))
        )
        db.session.commit()
        db.session.add(
            DoseSchedule(plan_id=plan.id, period="Morning", time=time(8, 0))
        )

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_medication_plan_rejects_unknown_patient_or_medicine(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)

        for patient_id, medicine_id in (
            (uuid4(), medicine.id),
            (patient.id, uuid4()),
        ):
            with self.subTest(patient_id=patient_id, medicine_id=medicine_id):
                plan = MedicationPlan(
                    care_home_id=care_home.id,
                    patient_id=patient_id,
                    medicine_id=medicine_id,
                )
                db.session.add(plan)
                with self.assertRaises(IntegrityError):
                    db.session.commit()
                db.session.rollback()

    def test_plan_rejects_patient_from_another_care_home(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")
        patient = self.create_patient(second_home)
        medicine = self.create_medicine(first_home)
        plan = MedicationPlan(
            care_home_id=first_home.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        db.session.add(plan)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_plan_rejects_medicine_from_another_care_home(self):
        first_home = self.create_care_home("willow-creek")
        second_home = self.create_care_home("oak-grove")
        patient = self.create_patient(first_home)
        medicine = self.create_medicine(second_home)
        plan = MedicationPlan(
            care_home_id=first_home.id,
            patient_id=patient.id,
            medicine_id=medicine.id,
        )
        db.session.add(plan)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_soft_deactivation_preserves_related_records(self):
        care_home = self.create_care_home()
        patient = self.create_patient(care_home)
        medicine = self.create_medicine(care_home)
        plan = self.create_plan(care_home, patient, medicine)
        dose = DoseSchedule(
            plan_id=plan.id,
            period="Night",
            time=time(20, 0),
        )
        db.session.add(dose)
        db.session.commit()

        patient.deactivate()
        medicine.deactivate()
        plan.deactivate()
        db.session.commit()

        self.assertFalse(db.session.get(Patient, patient.id).is_active)
        self.assertFalse(db.session.get(Medicine, medicine.id).is_active)
        persisted_plan = db.session.get(MedicationPlan, plan.id)
        self.assertFalse(persisted_plan.is_active)
        self.assertEqual(persisted_plan.patient_id, patient.id)
        self.assertEqual(persisted_plan.medicine_id, medicine.id)
        self.assertIsNotNone(persisted_plan.deactivated_at)
        self.assertEqual(len(persisted_plan.dose_schedules), 1)


if __name__ == "__main__":
    unittest.main()
