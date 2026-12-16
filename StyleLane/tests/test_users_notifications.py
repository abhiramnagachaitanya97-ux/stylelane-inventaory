"""Tests for user management CRUD and notification workflows."""

from tests.conftest import login_as


def test_admin_can_create_update_and_delete_user(client, db):
    login_as(client, "admin", "Admin@123")

    res = client.post(
        "/users/create",
        data={
            "full_name": "Chloe Sterling",
            "username": "chloe",
            "email": "chloe@stylelane.io",
            "role": "store_manager",
            "assigned_store_id": "STR-LA02",
            "password": "Password123",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    user = db.get_user_by_username("chloe")
    assert user is not None
    assert user["role"] == "store_manager"

    # Update role to admin
    upd = client.post(
        f"/users/{user['user_id']}/update",
        data={
            "full_name": "Chloe Sterling",
            "email": "chloe@stylelane.io",
            "role": "admin",
            "assigned_store_id": "",
            "is_active": "true",
        },
        follow_redirects=True,
    )
    assert upd.status_code == 200
    assert db.get_user_by_id(user["user_id"])["role"] == "admin"

    # Delete user
    delete_res = client.post(f"/users/{user['user_id']}/delete", follow_redirects=True)
    assert delete_res.status_code == 200
    assert db.get_user_by_id(user["user_id"]) is None


def test_notifications_mark_read_and_dashboard_stats_api(client, db):
    login_as(client, "admin", "Admin@123")

    api_res = client.get("/api/dashboard-stats")
    assert api_res.status_code == 200
    payload = api_res.get_json()
    assert "category_chart" in payload
    assert "store_chart" in payload

    res_all = client.post("/notifications/read-all", follow_redirects=True)
    assert res_all.status_code == 200
    assert len(db.list_notifications(unread_only=True)) == 0
