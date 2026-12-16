"""Admin-only user management and RBAC administration routes."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from models.entities import VALID_ROLES, generate_id, utc_now_iso
from services.auth_service import hash_password, roles_required

users_bp = Blueprint("users", __name__, url_prefix="/users")


@users_bp.route("/")
@roles_required("admin")
def index():
    db = current_app.extensions["db"]
    users = db.list_users()
    stores = db.list_stores()
    store_map = {s["store_id"]: s for s in stores}
    enriched_users = []
    for u in users:
        st = store_map.get(u.get("assigned_store_id"), {})
        enriched_users.append(
            {
                **u,
                "assigned_store_name": st.get("name", "All Stores"),
                "assigned_store_code": st.get("code", ""),
            }
        )
    return render_template("users/index.html", users=enriched_users, stores=stores)


@users_bp.route("/create", methods=["POST"])
@roles_required("admin")
def create():
    db = current_app.extensions["db"]
    username = request.form.get("username", "").strip().lower()
    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    password = request.form.get("password", "")
    role = request.form.get("role", "store_manager").strip().lower()
    assigned_store_id = request.form.get("assigned_store_id", "").strip() or None

    if not username or not full_name or not email or not password:
        flash("Username, full name, email, and password are required.", "danger")
        return redirect(url_for("users.index"))

    if len(password) < 6:
        flash("Password must be at least 6 characters long.", "danger")
        return redirect(url_for("users.index"))

    if role not in VALID_ROLES:
        flash("Invalid role selected.", "danger")
        return redirect(url_for("users.index"))

    if db.get_user_by_username(username):
        flash(f"Username '{username}' is already taken.", "danger")
        return redirect(url_for("users.index"))

    db.create_user(
        {
            "user_id": generate_id("USR"),
            "username": username,
            "full_name": full_name,
            "email": email,
            "password_hash": hash_password(password),
            "role": role,
            "assigned_store_id": assigned_store_id if role == "store_manager" else None,
            "is_active": True,
            "created_at": utc_now_iso(),
        }
    )
    flash(f"User '{username}' created with role '{role}'.", "success")
    return redirect(url_for("users.index"))


@users_bp.route("/<user_id>/update", methods=["POST"])
@roles_required("admin")
def update(user_id: str):
    db = current_app.extensions["db"]
    user = db.get_user_by_id(user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("users.index"))

    full_name = request.form.get("full_name", "").strip()
    email = request.form.get("email", "").strip()
    role = request.form.get("role", user["role"]).strip().lower()
    assigned_store_id = request.form.get("assigned_store_id", "").strip() or None
    is_active = request.form.get("is_active", "true").lower() == "true"
    new_password = request.form.get("new_password", "").strip()

    if role not in VALID_ROLES:
        flash("Invalid role.", "danger")
        return redirect(url_for("users.index"))

    if user_id == session.get("user_id") and (not is_active or role != "admin"):
        flash("You cannot deactivate or demote your own active Admin account.", "warning")
        return redirect(url_for("users.index"))

    updates = {
        "full_name": full_name or user["full_name"],
        "email": email or user["email"],
        "role": role,
        "assigned_store_id": assigned_store_id if role == "store_manager" else None,
        "is_active": is_active,
    }
    if new_password:
        if len(new_password) < 6:
            flash("New password must be at least 6 characters.", "danger")
            return redirect(url_for("users.index"))
        updates["password_hash"] = hash_password(new_password)

    db.update_user(user_id, updates)
    flash(f"User '{user['username']}' updated successfully.", "success")
    return redirect(url_for("users.index"))


@users_bp.route("/<user_id>/delete", methods=["POST"])
@roles_required("admin")
def delete(user_id: str):
    db = current_app.extensions["db"]
    if user_id == session.get("user_id"):
        flash("You cannot delete your own logged-in account.", "warning")
        return redirect(url_for("users.index"))

    user = db.get_user_by_id(user_id)
    if not user:
        flash("User not found.", "danger")
        return redirect(url_for("users.index"))

    db.delete_user(user_id)
    flash(f"User '{user['username']}' removed.", "info")
    return redirect(url_for("users.index"))
