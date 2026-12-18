"""StyleLane Flask application factory and entry point."""

import os
from flask import Flask, render_template

from config import Config
from database.db_manager import create_database_backend, seed_initial_data
from routes import register_blueprints
from services.auth_service import get_current_user
from services.formatting import format_inr
from services.s3_service import S3Service
from services.sns_service import SNSService


def create_app(config_class=Config) -> Flask:
    """Create and configure the StyleLane Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize database backend (SQLite locally, DynamoDB on AWS)
    db = create_database_backend(config_class)
    db.init_db()
    seed_initial_data(db)

    sns_service = SNSService(config_class)
    s3_service = S3Service(config_class)

    app.extensions["db"] = db
    app.extensions["sns"] = sns_service
    app.extensions["s3"] = s3_service

    register_blueprints(app)

    @app.template_filter("inr")
    def inr_filter(value, decimals: int = 2) -> str:
        return format_inr(value, decimals=decimals)

    @app.context_processor
    def inject_global_context():
        user = get_current_user(db)
        unread_count = 0
        if user:
            unread_count = len(db.list_notifications(unread_only=True, limit=100))
        return {
            "current_user": user,
            "unread_notifications_count": unread_count,
            "db_backend": app.config.get("DB_BACKEND", "sqlite"),
            "sns_configured": sns_service.is_configured,
            "s3_enabled": s3_service.enabled and bool(s3_service.bucket_name),
        }

    @app.errorhandler(403)
    def forbidden(_err):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def not_found(_err):
        return render_template("errors/404.html"), 404

    return app


app = (
    None
    if os.environ.get("STYLELANE_SKIP_DEFAULT_APP", "false").lower() == "true"
    else create_app()
)

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug)
