import unittest
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app import create_app
from app.extensions import db
from app.models import CareHome, User


class CareHomeAndUserModelTests(unittest.TestCase):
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

    def create_care_home(self):
        care_home = CareHome(name=" Willow Creek ", slug=" Willow-Creek ")
        db.session.add(care_home)
        db.session.commit()
        return care_home

    def test_care_home_creation_uses_uuid_and_utc_timestamps(self):
        care_home = self.create_care_home()

        self.assertIsInstance(care_home.id, UUID)
        self.assertEqual(care_home.name, "Willow Creek")
        self.assertEqual(care_home.slug, "willow-creek")
        self.assertTrue(care_home.is_active)
        self.assertEqual(care_home.created_at.utcoffset().total_seconds(), 0)
        self.assertEqual(care_home.updated_at.utcoffset().total_seconds(), 0)

    def test_sqlite_foreign_keys_are_enabled(self):
        enabled = db.session.execute(text("PRAGMA foreign_keys")).scalar()

        self.assertEqual(enabled, 1)

    def test_user_creation_hashes_and_verifies_password(self):
        care_home = self.create_care_home()
        user = User(
            care_home_id=care_home.id,
            name="Sarah Chen",
            email="  SARAH@example.com ",
            role="administrator",
        )
        user.set_password("example-password")
        db.session.add(user)
        db.session.commit()

        self.assertIsInstance(user.id, UUID)
        self.assertEqual(user.email, "sarah@example.com")
        self.assertNotEqual(user.password_hash, "example-password")
        self.assertTrue(user.check_password("example-password"))
        self.assertFalse(user.check_password("incorrect-password"))
        with self.assertRaises(AttributeError):
            user.password_hash = "plaintext-value"

    def test_invalid_role_is_rejected(self):
        care_home = self.create_care_home()
        user = User(
            care_home_id=care_home.id,
            name="Invalid Role",
            email="invalid@example.com",
            role="viewer",
        )
        user.set_password("temporary-password")

        with self.assertRaises(ValueError):
            user.role = "superuser"

    def test_duplicate_normalized_email_is_rejected(self):
        care_home = self.create_care_home()
        first_user = User(
            care_home_id=care_home.id,
            name="First User",
            email="worker@example.com",
            role="healthcare_worker",
        )
        first_user.set_password("first-password")
        second_user = User(
            care_home_id=care_home.id,
            name="Second User",
            email=" WORKER@EXAMPLE.COM ",
            role="viewer",
        )
        second_user.set_password("second-password")
        db.session.add(first_user)
        db.session.commit()
        db.session.add(second_user)

        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()

    def test_relationships_and_deactivation_preserve_user(self):
        care_home = self.create_care_home()
        user = User(
            name="Care Worker",
            email="worker@example.com",
            role="healthcare_worker",
        )
        user.set_password("care-worker-password")
        db.session.add(user)
        user.care_home = care_home
        db.session.commit()

        self.assertEqual(user.care_home, care_home)
        self.assertIn(user, care_home.users)

        user.is_active = False
        db.session.commit()

        persisted_user = db.session.get(User, user.id)
        self.assertIsNotNone(persisted_user)
        self.assertFalse(persisted_user.is_active)
        self.assertEqual(persisted_user.care_home_id, care_home.id)

    def test_care_home_with_users_cannot_be_deleted(self):
        care_home = self.create_care_home()
        user = User(
            care_home_id=care_home.id,
            name="Care Worker",
            email="worker@example.com",
            role="healthcare_worker",
        )
        user.set_password("care-worker-password")
        db.session.add(user)
        db.session.commit()
        db.session.expire(care_home, ["users"])

        db.session.delete(care_home)
        with self.assertRaises(IntegrityError):
            db.session.commit()

        db.session.rollback()
        self.assertIsNotNone(db.session.get(CareHome, care_home.id))
        self.assertIsNotNone(db.session.get(User, user.id))


if __name__ == "__main__":
    unittest.main()
