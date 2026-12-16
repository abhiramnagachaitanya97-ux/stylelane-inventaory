"""Tests for authentication, password hashing, and Role-Based Access Control."""

from services.auth_service import hash_password, verify_password
from tests.conftest import login_as


def test_password_hashing_and_verification():
    hashed = hash_password("SecurePass@2026")
    assert hashed != "SecurePass@2026"
    assert verify_password(hashed, "SecurePass@2026") is True
    assert verify_password(hashed, "WrongPassword") is False


def test_unauthenticated_redirects_to_login(client):
    res = client.get("/dashboard", follow_redirects=False)
    assert res.status_code == 302
    assert "/login" in res.headers["Location"]


def test_admin_and_store_manager_login_and_logout(client):
    res = login_as(client, "admin", "Admin@123")
    assert res.status_code == 200
    assert b"Operations Dashboard" in res.data

    out = client.post("/logout", follow_redirects=True)
    assert out.status_code == 200
    assert b"Sign in to StyleLane" in out.data

    res_mgr = login_as(client, "manager", "Manager@123")
    assert res_mgr.status_code == 200
    assert b"Operations Dashboard" in res_mgr.data


def test_invalid_login_rejected(client):
    res = client.post(
        "/login",
        data={"username": "admin", "password": "wrong"},
        follow_redirects=True,
    )
    assert res.status_code == 401
    assert b"Invalid credentials" in res.data


def test_rbac_blocks_store_manager_from_user_management(client):
    login_as(client, "manager", "Manager@123")
    res = client.get("/users/")
    assert res.status_code == 403
    assert b"Admin Permissions Required" in res.data

    res_post = client.post(
        "/users/create",
        data={
            "username": "hacker",
            "full_name": "Unauthorized",
            "email": "u@stylelane.io",
            "password": "Password123",
            "role": "admin",
        },
    )
    assert res_post.status_code == 403
