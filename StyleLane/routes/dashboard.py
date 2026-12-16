"""Dashboard routes and analytics API endpoints."""

from flask import Blueprint, current_app, jsonify, render_template

from services.auth_service import login_required
from services.inventory_service import get_dashboard_summary

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def index():
    db = current_app.extensions["db"]
    summary = get_dashboard_summary(db)
    return render_template("dashboard/index.html", summary=summary)


@dashboard_bp.route("/api/dashboard-stats")
@login_required
def stats_api():
    db = current_app.extensions["db"]
    summary = get_dashboard_summary(db)
    return jsonify(
        {
            "category_chart": summary["category_chart"],
            "store_chart": summary["store_chart"],
            "stock_health_chart": summary["stock_health_chart"],
            "unread_notifications_count": summary["unread_notifications_count"],
        }
    )
