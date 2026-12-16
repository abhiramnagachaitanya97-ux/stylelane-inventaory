"""Authentication routes (login, logout) for StyleLane."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from services.auth_service import authenticate_user

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard.index"))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if session.get("user_id"):
        return redirect(url_for("dashboard.index"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        if not username or not password:
            flash("Please enter both username and password.", "danger")
            return render_template("auth/login.html", username=username), 400

        db = current_app.extensions["db"]
        user = authenticate_user(db, username, password)
        if not user:
            flash("Invalid credentials or inactive account.", "danger")
            return render_template("auth/login.html", username=username), 401

        session.clear()
        session["user_id"] = user["user_id"]
        session["username"] = user["username"]
        session["role"] = user["role"]
        session["full_name"] = user["full_name"]

        flash(f"Welcome back, {user['full_name']}!", "success")
        return redirect(url_for("dashboard.index"))

    return render_template("auth/login.html")


@auth_bp.route("/logout", methods=["POST", "GET"])
def logout():
    session.clear()
    flash("You have been signed out safely.", "info")
    return redirect(url_for("auth.login"))
