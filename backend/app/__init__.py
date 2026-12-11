import os

from flask import Flask

from .api import api_blueprint
from .config import CONFIG_BY_NAME, normalize_database_url
from .extensions import db, migrate


def create_app(config_object=None):
    app = Flask(__name__, instance_relative_config=True)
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
        app.config.from_object(CONFIG_BY_NAME["development"])
        app.config.from_mapping(config_object)
    else:
        app.config.from_object(config_object)

    db.init_app(app)
    migrate.init_app(app, db)
    app.register_blueprint(api_blueprint, url_prefix="/api")

    return app
