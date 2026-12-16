"""Tests for product catalog CRUD, search, inventory updates, and movements."""

from tests.conftest import login_as


def test_create_search_edit_delete_product(client, db):
    login_as(client, "admin", "Admin@123")

    # Create product with initial stock
    res = client.post(
        "/products/create",
        data={
            "name": "Cashmere Blazer",
            "sku": "SL-OUT-999",
            "category": "Outerwear",
            "price": "320.00",
            "min_stock_level": "8",
            "initial_store_id": "STR-NYC01",
            "initial_quantity": "15",
            "description": "Tailored winter blazer",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    assert b"Cashmere Blazer" in res.data

    prod = db.get_product_by_sku("SL-OUT-999")
    assert prod is not None
    assert prod["price"] == 320.0

    # Search
    search_res = client.get("/products/?search=SL-OUT-999")
    assert b"Cashmere Blazer" in search_res.data

    # Edit
    edit_res = client.post(
        f"/products/{prod['product_id']}/edit",
        data={
            "name": "Cashmere Double Blazer",
            "sku": "SL-OUT-999",
            "category": "Outerwear",
            "price": "345.00",
            "min_stock_level": "6",
            "description": "Updated description",
        },
        follow_redirects=True,
    )
    assert edit_res.status_code == 200
    assert b"Cashmere Double Blazer" in edit_res.data
    assert db.get_product(prod["product_id"])["price"] == 345.0

    # Delete
    del_res = client.post(
        f"/products/{prod['product_id']}/delete",
        follow_redirects=True,
    )
    assert del_res.status_code == 200
    assert db.get_product(prod["product_id"]) is None


def test_inventory_adjustment_logs_movement_and_triggers_low_stock_alert(client, db):
    login_as(client, "manager", "Manager@123")

    before_notes = len(db.list_notifications())

    # Set PRD-1001 in STR-NYC01 to 5 (below min_stock_level 12 -> triggers low stock alert)
    res = client.post(
        "/inventory/adjust",
        data={
            "store_id": "STR-NYC01",
            "product_id": "PRD-1001",
            "mode": "set",
            "quantity": "5",
            "movement_type": "sale",
            "reason": "VIP event sales",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    inv = db.get_inventory_item("STR-NYC01", "PRD-1001")
    assert inv["quantity"] == 5

    movements = db.list_stock_movements(product_id="PRD-1001", store_id="STR-NYC01")
    assert len(movements) >= 1
    assert movements[0]["new_quantity"] == 5

    after_notes = len(db.list_notifications())
    assert after_notes == before_notes + 1
