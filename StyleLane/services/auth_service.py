"""Authentication, password hashing, and RBAC helpers for StyleLane."""

from functools import wraps
from typing import Optional

from flask import abort, current_app, flash, redirect, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash


def hash_password(password: str) -> str:
    """Hash a plaintext password using Werkzeug's secure hashing."""
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plaintext password against its stored hash."""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def authenticate_user(db, username: str, password: str) -> Optional[dict]:
    """Validate credentials and return the active user dict, or None."""
    if not username or not password:
        return None
    user = db.get_user_by_username(username)
    if not user or not user.get("is_active", True):
        return None
    if not verify_password(user["password_hash"], password):
        return None
    return user


def get_current_user(db=None) -> Optional[dict]:
    """Fetch the currently logged-in user from session."""
    user_id = session.get("user_id")
    if not user_id:
        return None
    database = db or current_app.extensions.get("db")
    if not database:
        return None
    user = database.get_user_by_id(user_id)
    if not user or not user.get("is_active", True):
        session.clear()
        return None
    return user


def login_required(view_func):
    """Require an authenticated user session to access a route."""

    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to access StyleLane.", "warning")
            return redirect(url_for("auth.login"))
        user = get_current_user()
        if not user:
            flash("Your session has expired or your account is inactive.", "warning")
            return redirect(url_for("auth.login"))
        return view_func(*args, **kwargs)

    return wrapped


def roles_required(*allowed_roles: str):
    """Require the authenticated user to hold one of the specified roles."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                flash("Please sign in to continue.", "warning")
                return redirect(url_for("auth.login"))
            user = get_current_user()
            if not user:
                return redirect(url_for("auth.login"))
            if user.get("role") not in allowed_roles:
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
