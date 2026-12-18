"""Tests for product catalog CRUD, search, inventory updates, INR formatting, and images."""

from io import BytesIO
from unittest.mock import MagicMock

from services.formatting import format_inr
from services.image_service import PLACEHOLDER_IMAGE_URL, resolve_product_image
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


def test_inr_indian_number_formatting_and_no_usd_in_pages(client, db):
    assert format_inr(125000) == "₹1,25,000.00"
    assert format_inr(1234567.5) == "₹12,34,567.50"
    assert format_inr(249) == "₹249.00"
    assert format_inr(125000, decimals=0) == "₹1,25,000"
    assert format_inr(-10500.25) == "-₹10,500.25"

    login_as(client, "admin", "Admin@123")
    for url in ("/dashboard", "/products/", "/inventory/", "/stores/", "/products/PRD-1001"):
        res = client.get(url)
        assert res.status_code == 200
        html = res.data.decode("utf-8")
        assert "₹" in html
        assert "$" not in html


def test_auto_product_image_matching_and_placeholder():
    assert resolve_product_image("Tailored Wool Trench Coat", "Outerwear") == "/static/images/catalog/trench-coat.svg"
    assert resolve_product_image("Custom Accessory Piece", "Accessories") == "/static/images/catalog/leather-tote.svg"
    assert resolve_product_image("Unclassified Item", "CustomCategory") == PLACEHOLDER_IMAGE_URL
    assert resolve_product_image("Coat", "Outerwear", "https://bucket.s3.amazonaws.com/coat.jpg") == "https://bucket.s3.amazonaws.com/coat.jpg"


def test_product_detail_and_admin_only_image_upload(app, client, db):
    # Store manager can view product details, but cannot upload custom images
    login_as(client, "manager", "Manager@123")
    detail_res = client.get("/products/PRD-1001")
    assert detail_res.status_code == 200
    assert b"Tailored Wool Trench Coat" in detail_res.data
    assert b"/static/images/catalog/trench-coat.svg" in detail_res.data

    mgr_upload = client.post(
        "/products/PRD-1001/upload-image",
        data={"image": (BytesIO(b"fake-png"), "coat.png")},
        content_type="multipart/form-data",
    )
    assert mgr_upload.status_code == 403

    # Admin can upload image (mocked S3 enabled) and it displays in listing + detail
    client.post("/logout")
    login_as(client, "admin", "Admin@123")

    s3_service = app.extensions["s3"]
    s3_service.enabled = True
    s3_service.bucket_name = "stylelane-test-bucket"
    s3_service.region = "ap-south-1"
    s3_service._client = MagicMock()

    admin_upload = client.post(
        "/products/PRD-1001/upload-image",
        data={"image": (BytesIO(b"fake-png"), "trench.png")},
        content_type="multipart/form-data",
        follow_redirects=True,
    )
    assert admin_upload.status_code == 200
    s3_service._client.upload_fileobj.assert_called_once()

    updated_prod = db.get_product("PRD-1001")
    assert updated_prod["image_url"].startswith("https://stylelane-test-bucket.s3.ap-south-1.amazonaws.com/products/")

    listing_res = client.get("/products/")
    assert updated_prod["image_url"].encode("utf-8") in listing_res.data
    detail_after = client.get("/products/PRD-1001")
    assert updated_prod["image_url"].encode("utf-8") in detail_after.data
