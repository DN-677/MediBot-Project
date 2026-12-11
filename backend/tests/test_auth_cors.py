import unittest

from app import create_app


class LocalAuthCorsTests(unittest.TestCase):
    def setUp(self):
        self.frontend_origin = "http://127.0.0.1:8000"
        self.app = create_app(
            {
                "APP_ENV": "testing",
                "TESTING": True,
                "SECRET_KEY": "cors-test-key-that-is-at-least-thirty-two-characters",
                "SQLALCHEMY_DATABASE_URI": "sqlite://",
                "CORS_ALLOWED_ORIGINS": [self.frontend_origin],
            }
        )
        self.client = self.app.test_client()

    def test_development_defaults_to_the_exact_local_frontend_origin(self):
        app = create_app()
        self.assertEqual(
            app.config["CORS_ALLOWED_ORIGINS"],
            ("http://127.0.0.1:8000",),
        )

    def test_local_frontend_can_reach_health_and_csrf_endpoints(self):
        health = self.client.get(
            "/api/health",
            headers={"Origin": self.frontend_origin},
        )
        self.assertEqual(health.status_code, 200)
        self.assertEqual(
            health.headers.get("Access-Control-Allow-Origin"),
            self.frontend_origin,
        )

        csrf = self.client.get(
            "/api/auth/csrf",
            headers={"Origin": self.frontend_origin},
        )
        self.assertEqual(csrf.status_code, 200)
        self.assertEqual(
            csrf.headers.get("Access-Control-Allow-Origin"),
            self.frontend_origin,
        )
        self.assertEqual(
            csrf.headers.get("Access-Control-Allow-Credentials"),
            "true",
        )
        self.assertTrue(csrf.get_json()["csrf_token"])

    def test_csrf_logout_and_unauthenticated_session_route(self):
        token = self.client.get("/api/auth/csrf").get_json()["csrf_token"]
        logout = self.client.post(
            "/api/auth/logout",
            headers={
                "Origin": self.frontend_origin,
                "X-CSRFToken": token,
            },
        )
        self.assertEqual(logout.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

    def test_preflight_allows_credentialed_json_csrf_requests(self):
        response = self.client.open(
            "/api/auth/login",
            method="OPTIONS",
            headers={
                "Origin": self.frontend_origin,
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type,x-csrftoken",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Origin"),
            self.frontend_origin,
        )
        self.assertEqual(
            response.headers.get("Access-Control-Allow-Credentials"),
            "true",
        )
        self.assertIn(
            "x-csrftoken",
            response.headers.get("Access-Control-Allow-Headers", "").lower(),
        )


if __name__ == "__main__":
    unittest.main()
