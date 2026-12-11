import tempfile
import unittest
from pathlib import Path

from sqlalchemy import select

from app import create_app
from app.extensions import db
from app.models import CareHome, Patient


class LocalPersistenceTests(unittest.TestCase):
    def test_sqlite_records_survive_application_recreation(self):
        with tempfile.TemporaryDirectory() as directory:
            database_path = Path(directory) / "prototype.sqlite"
            config = {
                "APP_ENV": "testing",
                "TESTING": True,
                "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path}",
                "SECRET_KEY": "local-persistence-test-key-at-least-thirty-two",
                "CORS_ALLOWED_ORIGINS": ["http://127.0.0.1:8000"],
                "RATELIMIT_STORAGE_URI": "memory://",
            }

            first_app = create_app(config)
            with first_app.app_context():
                db.create_all()
                home = CareHome(name="Local Test Home", slug="local-test-home")
                db.session.add(home)
                db.session.flush()
                patient = Patient(
                    care_home_id=home.id,
                    name="Persisted resident",
                    age=81,
                    room="P-01",
                    bed_number="01",
                )
                db.session.add(patient)
                db.session.commit()
                patient_id = patient.id
                db.session.remove()
                db.engine.dispose()

            second_app = create_app(config)
            with second_app.app_context():
                persisted = db.session.scalar(
                    select(Patient).where(Patient.id == patient_id)
                )
                self.assertIsNotNone(persisted)
                self.assertEqual(persisted.name, "Persisted resident")
                self.assertEqual(persisted.care_home.name, "Local Test Home")
                db.session.remove()
                db.engine.dispose()


if __name__ == "__main__":
    unittest.main()
