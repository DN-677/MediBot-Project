import unittest
from pathlib import Path

from app import create_app

FRONTEND_ROOT = Path(__file__).resolve().parents[2]


class FrontendServingTests(unittest.TestCase):
    def setUp(self):
        self.frontend_origin = "http://127.0.0.1:5000"
        self.app = create_app(
            {
                "APP_ENV": "testing",
                "TESTING": True,
                "SECRET_KEY": "frontend-test-key-with-at-least-thirty-two-characters",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "CORS_ALLOWED_ORIGINS": [self.frontend_origin],
            }
        )
        self.client = self.app.test_client()

    def test_root_and_named_frontend_pages_are_served(self):
        root = self.client.get("/")
        index = self.client.get("/index.html")
        login = self.client.get("/login.html")

        self.assertEqual(root.status_code, 200)
        self.assertEqual(root.data, index.data)
        self.assertIn(b"MediBot", root.data)
        self.assertEqual(login.status_code, 200)
        self.assertIn(b"login-form", login.data)
        root.close()
        index.close()
        login.close()

    def test_only_css_and_javascript_assets_are_served(self):
        assets = (
            (FRONTEND_ROOT / "css", "*.css", "text/css"),
            (FRONTEND_ROOT / "js", "*.js", "javascript"),
        )
        for directory, pattern, expected_type in assets:
            for asset_path in directory.rglob(pattern):
                route = "/" + asset_path.relative_to(FRONTEND_ROOT).as_posix()
                with self.subTest(asset=route):
                    response = self.client.get(route)
                    self.assertEqual(response.status_code, 200)
                    self.assertIn(expected_type, response.mimetype)
                    response.close()

        api_config = self.client.get("/js/services/api-config.js")
        self.assertIn(b"getApiBaseUrl", api_config.data)
        api_config.close()

        invalid_css = self.client.get("/css/login.js")
        invalid_javascript = self.client.get("/js/login.css")
        self.assertEqual(invalid_css.status_code, 404)
        self.assertEqual(invalid_javascript.status_code, 404)
        invalid_css.close()
        invalid_javascript.close()

    def test_frontend_routes_do_not_expose_private_files(self):
        for path in (
            "/.env",
            "/README.md",
            "/backend/wsgi.py",
            "/backend/requirements.txt",
            "/backend/.env",
            "/backend/instance/medibot.db",
            "/backend/migrations/env.py",
            "/instance/medibot.db",
            "/migrations/env.py",
            "/static/__init__.py",
            "/css/..%2F..%2Fbackend%2Fwsgi.py",
            "/js/..%2F..%2Fbackend%2Fwsgi.py",
        ):
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 404)

    def test_existing_api_authentication_and_csrf_routes_remain_available(self):
        health = self.client.get(
            "/api/health",
            headers={"Origin": self.frontend_origin},
        )
        self.assertEqual(health.status_code, 200)
        self.assertEqual(
            health.headers.get("Access-Control-Allow-Origin"),
            self.frontend_origin,
        )

        current_user = self.client.get("/api/auth/me")
        self.assertEqual(current_user.status_code, 401)

        csrf = self.client.get("/api/auth/csrf")
        self.assertEqual(csrf.status_code, 200)
        csrf_token = csrf.get_json()["csrf_token"]

        same_origin = {"Origin": self.frontend_origin}
        rejected_logout = self.client.post(
            "/api/auth/logout",
            headers=same_origin,
        )
        self.assertEqual(rejected_logout.status_code, 400)

        same_origin["X-CSRFToken"] = csrf_token
        logout = self.client.post(
            "/api/auth/logout",
            headers=same_origin,
        )
        self.assertEqual(logout.status_code, 200)


if __name__ == "__main__":
    unittest.main()
