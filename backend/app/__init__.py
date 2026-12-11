import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from flask import Flask, abort, jsonify, request, send_from_directory
from flask_cors import CORS
from flask_wtf.csrf import CSRFError
from werkzeug.exceptions import TooManyRequests
from werkzeug.security import generate_password_hash

from .api import api_blueprint
from .config import CONFIG_BY_NAME, normalize_database_url
from .extensions import csrf, db, enable_sqlite_foreign_keys, limiter, migrate

# Register every model before Flask-Migrate reads SQLAlchemy metadata.
from . import models
from .auth import auth_blueprint, users_blueprint
from .cli import register_cli_commands

_FRONTEND_ROOT = Path(__file__).resolve().parents[2]


def create_app(config_object=None):
    app = Flask(__name__, instance_relative_config=True, static_folder=None)
    os.makedirs(app.instance_path, exist_ok=True)

    if config_object is None or isinstance(config_object, str):
        environment = config_object or os.getenv("APP_ENV", "development")
        try:
            config_class = CONFIG_BY_NAME[environment.lower()]
        except KeyError as error:
            raise ValueError(f"Unknown application environment: {environment}") from error

        if config_class.__name__ == "ProductionConfig":
            database_url = os.getenv("DATABASE_URL")
            if not database_url:
                raise RuntimeError("DATABASE_URL must be set in production.")
            app.config.from_object(config_class)
            app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_url(database_url)
        else:
            app.config.from_object(config_class)
            database_url = os.getenv("DATABASE_URL")
            if database_url:
                app.config["SQLALCHEMY_DATABASE_URI"] = normalize_database_url(database_url)
    elif isinstance(config_object, dict):
        environment = str(config_object.get("APP_ENV", "development")).lower()
        try:
            config_class = CONFIG_BY_NAME[environment]
        except KeyError as error:
            raise ValueError(f"Unknown application environment: {environment}") from error
        app.config.from_object(config_class)
        app.config.from_mapping(config_object)
    else:
        app.config.from_object(config_object)

    environment = str(app.config.get("APP_ENV", "development")).lower()
    if not app.config.get("SECRET_KEY"):
        if environment == "production":
            raise RuntimeError("SECRET_KEY must be set in production.")
        app.config["SECRET_KEY"] = secrets.token_urlsafe(32)
    if environment == "production":
        if len(app.config["SECRET_KEY"]) < 32:
            raise RuntimeError(
                "Production SECRET_KEY must contain at least 32 characters."
            )
        if (
            not app.config.get("SESSION_COOKIE_HTTPONLY")
            or not app.config.get("SESSION_COOKIE_SECURE")
            or app.config.get("SESSION_COOKIE_SAMESITE") != "None"
            or not app.config.get("WTF_CSRF_ENABLED")
        ):
            raise RuntimeError(
                "Production session cookies and CSRF protection must be enabled securely."
            )
        if not app.config.get("CORS_ALLOWED_ORIGINS"):
            raise RuntimeError("CORS_ALLOWED_ORIGINS must be configured in production.")
        storage_uri = app.config.get("RATELIMIT_STORAGE_URI", "")
        if not storage_uri.startswith(("redis://", "rediss://")):
            raise RuntimeError(
                "Production RATELIMIT_STORAGE_URI must use a shared Redis service."
            )

    origins = app.config.get("CORS_ALLOWED_ORIGINS", ())
    if isinstance(origins, str):
        origins = tuple(origin.strip() for origin in origins.split(",") if origin.strip())
    for origin in origins:
        parsed_origin = urlsplit(origin)
        if (
            origin == "*"
            or parsed_origin.scheme not in {"http", "https"}
            or not parsed_origin.netloc
            or parsed_origin.path
            or parsed_origin.query
            or parsed_origin.fragment
            or parsed_origin.username is not None
            or parsed_origin.password is not None
            or (environment == "production" and parsed_origin.scheme != "https")
        ):
            raise ValueError(f"Invalid frontend origin in CORS_ALLOWED_ORIGINS: {origin}")
    app.config["CORS_ALLOWED_ORIGINS"] = tuple(origins)
    app.config["DUMMY_PASSWORD_HASH"] = generate_password_hash(secrets.token_urlsafe(32))

    CORS(
        app,
        resources={r"/api/*": {"origins": app.config["CORS_ALLOWED_ORIGINS"]}},
        supports_credentials=True,
        allow_headers=["Content-Type", "X-CSRFToken", "X-CSRF-Token"],
        methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    )
    csrf.init_app(app)
    limiter.init_app(app)

    @app.before_request
    def enforce_trusted_origin():
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            origin = request.headers.get("Origin")
            if origin and origin not in app.config["CORS_ALLOWED_ORIGINS"]:
                return jsonify({"error": "Origin is not allowed."}), 403

    @app.after_request
    def disable_sensitive_response_caching(response):
        if request.path.startswith(
            (
                "/api/auth/",
                "/api/users",
                "/api/patients",
                "/api/medicines",
                "/api/medication-plans",
                "/api/medication-events",
                "/api/deliveries",
            )
        ):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.errorhandler(CSRFError)
    def handle_csrf_error(error):
        return jsonify({"error": "CSRF validation failed."}), 400

    @app.errorhandler(TooManyRequests)
    def handle_rate_limit_error(error):
        return jsonify({"error": "Too many requests. Please try again later."}), 429

    db.init_app(app)
    with app.app_context():
        enable_sqlite_foreign_keys(db.engine)
    migrate.init_app(app, db)

    @app.get("/")
    @app.get("/index.html")
    def serve_frontend_index():
        return send_from_directory(_FRONTEND_ROOT, "index.html")

    @app.get("/login.html")
    def serve_frontend_login():
        return send_from_directory(_FRONTEND_ROOT, "login.html")

    @app.get("/css/<path:filename>")
    def serve_frontend_css(filename):
        if not _is_frontend_asset(filename, ".css"):
            abort(404)
        return send_from_directory(_FRONTEND_ROOT / "css", filename)

    @app.get("/js/<path:filename>")
    def serve_frontend_javascript(filename):
        if not _is_frontend_asset(filename, ".js"):
            abort(404)
        return send_from_directory(_FRONTEND_ROOT / "js", filename)

    app.register_blueprint(api_blueprint, url_prefix="/api")
    app.register_blueprint(auth_blueprint, url_prefix="/api/auth")
    app.register_blueprint(users_blueprint, url_prefix="/api/users")
    register_cli_commands(app)

    return app


def _is_frontend_asset(filename, extension):
    normalized_parts = filename.replace("\\", "/").split("/")
    return (
        filename.lower().endswith(extension)
        and all(part and not part.startswith(".") for part in normalized_parts)
    )
