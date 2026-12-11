import unittest
import uuid

from flask import Blueprint, g, has_app_context, jsonify
from flask.testing import FlaskClient

from app import create_app
from app.auth.permissions import permission_required
from app.extensions import db
from app.models import CareHome, User


class IsolatedRequestTestClient(FlaskClient):
    def open(self, *args, **kwargs):
        if has_app_context():
            g.pop("csrf_token", None)
            g.pop("_current_user_loaded", None)
            g.pop("_current_user", None)
        return super().open(*args, **kwargs)


class AuthenticationTestCase(unittest.TestCase):
    def setUp(self):
        self.app = create_app(
            {
                "TESTING": True,
                "APP_ENV": "testing",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "SECRET_KEY": "test-key-that-is-at-least-thirty-two-characters",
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
        self.home = CareHome(name="Willow House", slug=f"willow-{uuid.uuid4().hex[:8]}")
        self.other_home = CareHome(name="Oak House", slug=f"oak-{uuid.uuid4().hex[:8]}")
        db.session.add_all([self.home, self.other_home])
        db.session.flush()
        self.admin = self.create_user(
            self.home, "Administrator", "admin@example.com", "administrator"
        )
        self.worker = self.create_user(
            self.home, "Healthcare Worker", "worker@example.com", "healthcare_worker"
        )
        self.viewer = self.create_user(
            self.home, "Viewer", "viewer@example.com", "viewer"
        )
        db.session.commit()
        self.register_permission_probe()

    def tearDown(self):
        db.session.remove()
        db.drop_all()
        db.engine.dispose()
        self.context.pop()

    def create_user(
        self,
        care_home,
        name,
        email,
        role,
        password="a-strong-password-123",
        active=True,
    ):
        user = User(
            care_home_id=care_home.id,
            name=name,
            email=email,
            role=role,
            is_active=active,
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()
        return user

    def register_permission_probe(self):
        probe = Blueprint("permission_probe", __name__)

        @probe.get("/patient-read")
        @permission_required("patients:read")
        def patient_read():
            return jsonify({"ok": True})

        @probe.post("/patient-write")
        @permission_required("patients:write")
        def patient_write():
            return jsonify({"ok": True})

        @probe.get("/user-management")
        @permission_required("users:manage")
        def user_management():
            return jsonify({"ok": True})

        self.app.register_blueprint(probe, url_prefix="/__test_permissions")

    def csrf_token(self):
        response = self.client.get("/api/auth/csrf")
        self.assertEqual(response.status_code, 200)
        return response.get_json()["csrf_token"]

    def csrf_headers(self, token=None):
        return {"X-CSRFToken": token or self.csrf_token()}

    def login(self, email, password="a-strong-password-123"):
        return self.client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
            headers=self.csrf_headers(),
        )

    def login_as(self, user):
        response = self.login(user.email)
        self.assertEqual(response.status_code, 200)
        return response


class AuthenticationTests(AuthenticationTestCase):
    def test_successful_login_returns_safe_profile_and_replaces_csrf_token(self):
        old_csrf_token = self.csrf_token()
        response = self.client.post(
            "/api/auth/login",
            json={"email": "  ADMIN@EXAMPLE.COM ", "password": "a-strong-password-123"},
            headers=self.csrf_headers(old_csrf_token),
        )

        self.assertEqual(response.status_code, 200)
        user_payload = response.get_json()["user"]
        self.assertEqual(user_payload["email"], "admin@example.com")
        self.assertEqual(user_payload["role"], "administrator")
        self.assertNotIn("password_hash", user_payload)
        self.assertNotIn("_password_hash", user_payload)
        self.assertIn("HttpOnly", response.headers["Set-Cookie"])
        self.assertIn("SameSite=Lax", response.headers["Set-Cookie"])
        self.assertNotEqual(self.csrf_token(), old_csrf_token)

    def test_incorrect_password_and_unknown_email_have_same_response(self):
        incorrect = self.login("admin@example.com", "wrong-password")
        unknown = self.login("missing@example.com", "wrong-password")

        self.assertEqual(incorrect.status_code, 401)
        self.assertEqual(unknown.status_code, 401)
        self.assertEqual(incorrect.get_json(), unknown.get_json())

    def test_inactive_user_and_inactive_care_home_cannot_log_in(self):
        inactive_user = self.create_user(
            self.home,
            "Inactive",
            "inactive@example.com",
            "viewer",
            active=False,
        )
        inactive_home = CareHome(
            name="Inactive Home",
            slug=f"inactive-{uuid.uuid4().hex[:8]}",
            is_active=False,
        )
        db.session.add(inactive_home)
        db.session.flush()
        home_user = self.create_user(
            inactive_home, "Home User", "home-user@example.com", "viewer"
        )
        db.session.commit()

        for user in (inactive_user, home_user):
            response = self.login(user.email)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.get_json()["error"], "Invalid email or password.")

    def test_current_user_and_logout(self):
        self.login_as(self.admin)
        profile = self.client.get("/api/auth/me")
        self.assertEqual(profile.status_code, 200)
        self.assertEqual(profile.get_json()["user"]["id"], str(self.admin.id))

        logout = self.client.post(
            "/api/auth/logout",
            headers=self.csrf_headers(),
        )
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_unauthenticated_access_is_rejected(self):
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)
        self.assertEqual(self.client.get("/api/users").status_code, 401)

    def test_admin_can_manage_users_and_create_user_stays_in_same_home(self):
        self.login_as(self.admin)
        create = self.client.post(
            "/api/users",
            json={
                "name": "New Worker",
                "email": "new-worker@example.com",
                "password": "a-different-password-123",
                "role": "healthcare_worker",
            },
            headers=self.csrf_headers(),
        )

        self.assertEqual(create.status_code, 201)
        created_payload = create.get_json()["user"]
        self.assertEqual(created_payload["care_home"]["id"], str(self.home.id))
        self.assertNotIn("password_hash", created_payload)

        listing = self.client.get("/api/users")
        self.assertEqual(listing.status_code, 200)
        emails = {user["email"] for user in listing.get_json()["users"]}
        self.assertIn("new-worker@example.com", emails)
        self.assertNotIn("outsider@example.com", emails)

    def test_account_creation_rejects_caller_selected_care_home(self):
        self.login_as(self.admin)
        response = self.client.post(
            "/api/users",
            json={
                "name": "Cross Home",
                "email": "cross-home@example.com",
                "password": "a-different-password-123",
                "role": "viewer",
                "care_home_id": str(self.other_home.id),
            },
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 400)
        self.assertIsNone(
            db.session.scalar(
                db.select(User).where(User.email == "cross-home@example.com")
            )
        )

    def test_non_administrators_cannot_create_or_list_users(self):
        for user in (self.worker, self.viewer):
            self.client = self.app.test_client()
            self.login_as(user)
            response = self.client.post(
                "/api/users",
                json={
                    "name": "Unauthorized",
                    "email": f"unauthorized-{user.role}@example.com",
                    "password": "a-different-password-123",
                    "role": "viewer",
                },
                headers=self.csrf_headers(),
            )
            self.assertEqual(response.status_code, 403)
            self.assertEqual(self.client.get("/api/users").status_code, 403)

    def test_role_permissions_and_viewer_read_only_access(self):
        for user in (self.admin, self.worker, self.viewer):
            self.client = self.app.test_client()
            self.login_as(user)
            self.assertEqual(
                self.client.get("/__test_permissions/patient-read").status_code,
                200,
            )
            write = self.client.post(
                "/__test_permissions/patient-write",
                headers=self.csrf_headers(),
            )
            self.assertEqual(
                write.status_code,
                403 if user.role == "viewer" else 200,
            )
            management = self.client.get("/__test_permissions/user-management")
            self.assertEqual(
                management.status_code,
                200 if user.role == "administrator" else 403,
            )

    def test_role_change_deactivation_and_self_deactivation_protection(self):
        self.login_as(self.admin)
        target = self.create_user(
            self.home, "Target", "target@example.com", "viewer"
        )
        db.session.commit()

        change = self.client.patch(
            f"/api/users/{target.id}/role",
            json={"role": "healthcare_worker"},
            headers=self.csrf_headers(),
        )
        self.assertEqual(change.status_code, 200)
        self.assertEqual(change.get_json()["user"]["role"], "healthcare_worker")

        self_deactivate = self.client.post(
            f"/api/users/{self.admin.id}/deactivate",
            headers=self.csrf_headers(),
        )
        self.assertEqual(self_deactivate.status_code, 409)

        deactivate = self.client.post(
            f"/api/users/{target.id}/deactivate",
            headers=self.csrf_headers(),
        )
        self.assertEqual(deactivate.status_code, 200)
        self.assertFalse(deactivate.get_json()["user"]["is_active"])
        self.assertIsNotNone(db.session.get(User, target.id))

    def test_last_active_administrator_cannot_be_demoted(self):
        self.login_as(self.admin)
        response = self.client.patch(
            f"/api/users/{self.admin.id}/role",
            json={"role": "viewer"},
            headers=self.csrf_headers(),
        )
        self.assertEqual(response.status_code, 409)

    def test_users_are_isolated_by_care_home(self):
        other_user = self.create_user(
            self.other_home, "Other Admin", "outsider@example.com", "administrator"
        )
        db.session.commit()
        self.login_as(self.admin)

        listing = self.client.get("/api/users")
        emails = {user["email"] for user in listing.get_json()["users"]}
        self.assertNotIn(other_user.email, emails)

        change = self.client.patch(
            f"/api/users/{other_user.id}/role",
            json={"role": "viewer"},
            headers=self.csrf_headers(),
        )
        self.assertEqual(change.status_code, 404)

    def test_csrf_is_required_and_cors_only_allows_configured_frontend(self):
        no_token = self.client.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "a-strong-password-123"},
        )
        self.assertEqual(no_token.status_code, 400)

        allowed = self.client.get(
            "/api/auth/csrf",
            headers={"Origin": "https://frontend.example"},
        )
        self.assertEqual(
            allowed.headers.get("Access-Control-Allow-Origin"),
            "https://frontend.example",
        )
        token = allowed.get_json()["csrf_token"]
        denied = self.client.post(
            "/api/auth/login",
            json={"email": "admin@example.com", "password": "a-strong-password-123"},
            headers={
                "Origin": "https://untrusted.example",
                "X-CSRFToken": token,
            },
        )
        self.assertEqual(denied.status_code, 403)

    def test_login_is_rate_limited(self):
        token = self.csrf_token()
        responses = [
            self.client.post(
                "/api/auth/login",
                json={"email": "many-attempts@example.com", "password": "wrong"},
                headers={"X-CSRFToken": token},
            )
            for _ in range(6)
        ]

        self.assertEqual([response.status_code for response in responses[:5]], [401] * 5)
        self.assertEqual(responses[5].status_code, 429)
        self.assertEqual(
            responses[5].get_json()["error"],
            "Too many requests. Please try again later.",
        )

    def test_production_requires_secure_session_and_shared_rate_limit_storage(self):
        production_config = {
            "APP_ENV": "production",
            "SECRET_KEY": "test-key-that-is-at-least-thirty-two-characters",
            "CORS_ALLOWED_ORIGINS": ["https://frontend.example"],
        }
        with self.assertRaisesRegex(RuntimeError, "shared Redis"):
            create_app(
                {
                    **production_config,
                    "RATELIMIT_STORAGE_URI": "memory://",
                }
            )

        production_app = create_app(
            {
                **production_config,
                "RATELIMIT_STORAGE_URI": "rediss://redis.example:6379/0",
            }
        )
        self.assertTrue(production_app.config["SESSION_COOKIE_HTTPONLY"])
        self.assertTrue(production_app.config["SESSION_COOKIE_SECURE"])
        self.assertEqual(production_app.config["SESSION_COOKIE_SAMESITE"], "None")
        with production_app.app_context():
            db.engine.dispose()

    def test_initial_administrator_cli_is_one_time_and_interactive(self):
        db.session.query(User).delete()
        db.session.query(CareHome).delete()
        db.session.commit()
        runner = self.app.test_cli_runner()
        result = runner.invoke(
            args=["create-initial-admin"],
            input=(
                "First Home\nfirst-home\nFirst Administrator\n"
                "first-admin@example.com\n"
                "a-very-strong-initial-password\n"
                "a-very-strong-initial-password\n"
            ),
        )
        self.assertEqual(result.exit_code, 0, result.output)
        self.assertIn("Initial administrator created", result.output)
        self.assertIsNotNone(
            db.session.scalar(
                db.select(User).where(User.email == "first-admin@example.com")
            )
        )

        duplicate = runner.invoke(
            args=["create-initial-admin"],
            input=(
                "Another Home\nanother-home\nAnother Administrator\n"
                "another-admin@example.com\n"
                "another-strong-password\n"
                "another-strong-password\n"
            ),
        )
        self.assertNotEqual(duplicate.exit_code, 0)
        self.assertIn("User accounts already exist", duplicate.output)
