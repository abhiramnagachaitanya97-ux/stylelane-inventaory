"""Flask blueprint registration for StyleLane."""

from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.inventory import inventory_bp
from routes.notifications import notifications_bp
from routes.products import products_bp
from routes.shipments import shipments_bp
from routes.stores import stores_bp
from routes.users import users_bp


def register_blueprints(app) -> None:
    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(stores_bp)
    app.register_blueprint(shipments_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(users_bp)
