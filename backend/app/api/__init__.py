from flask import Blueprint

from .deliveries import deliveries_blueprint
from .health import health_blueprint
from .medication_events import medication_events_blueprint
from .medication_plans import medication_plans_blueprint
from .medicines import medicines_blueprint
from .patients import patients_blueprint

api_blueprint = Blueprint("api", __name__)
api_blueprint.register_blueprint(health_blueprint)
api_blueprint.register_blueprint(deliveries_blueprint, url_prefix="/deliveries")
api_blueprint.register_blueprint(
    medication_events_blueprint,
    url_prefix="/medication-events",
)
api_blueprint.register_blueprint(
    medication_plans_blueprint,
    url_prefix="/medication-plans",
)
api_blueprint.register_blueprint(medicines_blueprint, url_prefix="/medicines")
api_blueprint.register_blueprint(patients_blueprint, url_prefix="/patients")
