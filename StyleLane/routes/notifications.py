"""Notification center and Amazon SNS alert integration routes."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for

from services.auth_service import login_required, roles_required
from services.inventory_service import create_and_dispatch_notification

notifications_bp = Blueprint("notifications", __name__, url_prefix="/notifications")


@notifications_bp.route("/")
@login_required
def index():
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]
    filter_mode = request.args.get("filter", "all").strip().lower()
    unread_only = filter_mode == "unread"
    notifications = db.list_notifications(unread_only=unread_only, limit=100)
    unread_count = len(db.list_notifications(unread_only=True, limit=500))

    return render_template(
        "notifications/index.html",
        notifications=notifications,
        unread_count=unread_count,
        filter_mode=filter_mode,
        sns_enabled=sns_service.enabled,
        sns_configured=sns_service.is_configured,
        sns_topic_arn=sns_service.topic_arn,
    )


@notifications_bp.route("/<notification_id>/read", methods=["POST"])
@login_required
def mark_read(notification_id: str):
    db = current_app.extensions["db"]
    db.mark_notification_read(notification_id)
    flash("Notification marked as read.", "info")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/read-all", methods=["POST"])
@login_required
def mark_all_read():
    db = current_app.extensions["db"]
    count = db.mark_all_notifications_read()
    flash(f"Marked {count} notification(s) as read.", "success")
    return redirect(url_for("notifications.index"))


@notifications_bp.route("/test-sns", methods=["POST"])
@roles_required("admin")
def test_sns():
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]
    note = create_and_dispatch_notification(
        db=db,
        sns_service=sns_service,
        title="StyleLane System Alert Test",
        message="This is a verification alert from StyleLane Inventory Management.",
        severity="info",
        category="system",
        send_sns=True,
    )
    if note["sns_sent"]:
        flash(
            f"Test alert published to Amazon SNS (Message ID: {note['sns_message_id']}).",
            "success",
        )
    else:
        flash(
            "Test alert logged locally. Set SNS_ENABLED=true and SNS_TOPIC_ARN in .env to send via AWS SNS.",
            "warning",
        )
    return redirect(url_for("notifications.index"))
