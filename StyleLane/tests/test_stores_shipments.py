"""Tests for stores, inter-store stock transfers, and shipment lifecycle."""

from tests.conftest import login_as


def test_store_creation_and_stock_transfer(client, db):
    login_as(client, "admin", "Admin@123")

    res = client.post(
        "/stores/create",
        data={
            "name": "StyleLane Chicago Loop",
            "code": "CHI-04",
            "location": "Michigan Ave, Chicago, IL",
            "manager_name": "Noah Brooks",
            "phone": "312-555-0188",
            "email": "chicago@stylelane.io",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    new_store = db.get_store_by_code("CHI-04")
    assert new_store is not None

    # Transfer 10 units of PRD-1003 from STR-NYC01 (32) to CHI-04 (0)
    tr_res = client.post(
        "/stores/transfer",
        data={
            "from_store_id": "STR-NYC01",
            "to_store_id": new_store["store_id"],
            "product_id": "PRD-1003",
            "quantity": "10",
            "reason": "New store opening stock",
        },
        follow_redirects=True,
    )
    assert tr_res.status_code == 200
    assert db.get_inventory_item("STR-NYC01", "PRD-1003")["quantity"] == 22
    assert db.get_inventory_item(new_store["store_id"], "PRD-1003")["quantity"] == 10


def test_shipment_lifecycle_restocks_store_on_delivery(client, db):
    login_as(client, "manager", "Manager@123")

    before_qty = db.get_inventory_item("STR-NYC01", "PRD-1005")["quantity"]
    assert before_qty == 0

    # Create shipment
    res = client.post(
        "/shipments/create",
        data={
            "product_id": "PRD-1005",
            "store_id": "STR-NYC01",
            "supplier_name": "Milano Footwear Guild",
            "quantity": "18",
            "tracking_number": "TRK-TEST-888",
            "status": "pending",
            "expected_date": "2026-12-22",
        },
        follow_redirects=True,
    )
    assert res.status_code == 200
    shipments = [s for s in db.list_shipments() if s["tracking_number"] == "TRK-TEST-888"]
    assert len(shipments) == 1
    shipment_id = shipments[0]["shipment_id"]

    # Advance to shipped
    res_ship = client.post(
        f"/shipments/{shipment_id}/status",
        data={"status": "shipped"},
        follow_redirects=True,
    )
    assert res_ship.status_code == 200
    assert db.get_shipment(shipment_id)["status"] == "shipped"
    assert db.get_inventory_item("STR-NYC01", "PRD-1005")["quantity"] == 0

    # Advance to delivered -> auto-restocks store!
    res_del = client.post(
        f"/shipments/{shipment_id}/status",
        data={"status": "delivered"},
        follow_redirects=True,
    )
    assert res_del.status_code == 200
    assert db.get_shipment(shipment_id)["status"] == "delivered"
    assert db.get_inventory_item("STR-NYC01", "PRD-1005")["quantity"] == 18
