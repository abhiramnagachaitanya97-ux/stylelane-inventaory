"""Database manager selecting SQLite (local) or DynamoDB (AWS) and seeding defaults."""

from werkzeug.security import generate_password_hash

from database.dynamodb_backend import DynamoDBBackend
from database.sqlite_backend import SQLiteBackend
from models.entities import generate_id, utc_now_iso


def create_database_backend(config):
    """Instantiate the configured database backend."""
    backend_name = getattr(config, "DB_BACKEND", "sqlite").lower()
    if backend_name == "dynamodb":
        return DynamoDBBackend(
            region_name=config.AWS_REGION,
            table_prefix=config.DYNAMODB_TABLE_PREFIX,
            aws_access_key_id=config.AWS_ACCESS_KEY_ID,
            aws_secret_access_key=config.AWS_SECRET_ACCESS_KEY,
            endpoint_url=config.DYNAMODB_ENDPOINT_URL,
        )
    return SQLiteBackend(db_path=config.SQLITE_DB_PATH)


def seed_initial_data(db) -> None:
    """Populate initial demo users, stores, products, inventory, and shipments if empty."""
    if db.list_users() or db.list_stores():
        return

    # 1. Seed Stores
    stores = [
        {
            "store_id": "STR-NYC01",
            "name": "StyleLane Flagship NYC",
            "code": "NYC-01",
            "location": "5th Avenue, New York, NY",
            "manager_name": "Maya Lin",
            "phone": "+1 (212) 555-0148",
            "email": "nyc.flagship@stylelane.io",
            "status": "active",
        },
        {
            "store_id": "STR-LA02",
            "name": "StyleLane Sunset Boutique",
            "code": "LA-02",
            "location": "Melrose Ave, Los Angeles, CA",
            "manager_name": "Liam Vance",
            "phone": "+1 (310) 555-0192",
            "email": "la.sunset@stylelane.io",
            "status": "active",
        },
        {
            "store_id": "STR-ATX03",
            "name": "StyleLane Austin Domain",
            "code": "ATX-03",
            "location": "Rock Rose Ave, Austin, TX",
            "manager_name": "Sofia Patel",
            "phone": "+1 (512) 555-0174",
            "email": "austin@stylelane.io",
            "status": "active",
        },
    ]
    for s in stores:
        db.create_store(s)

    # 2. Seed Users (Admin + Store Manager)
    db.create_user(
        {
            "user_id": "USR-ADMIN01",
            "username": "admin",
            "full_name": "Elena Rostova",
            "email": "admin@stylelane.io",
            "password_hash": generate_password_hash("Admin@123"),
            "role": "admin",
            "assigned_store_id": None,
            "is_active": True,
        }
    )
    db.create_user(
        {
            "user_id": "USR-MGR01",
            "username": "manager",
            "full_name": "Maya Lin",
            "email": "maya.lin@stylelane.io",
            "password_hash": generate_password_hash("Manager@123"),
            "role": "store_manager",
            "assigned_store_id": "STR-NYC01",
            "is_active": True,
        }
    )

    # 3. Seed Products
    products = [
        {
            "product_id": "PRD-1001",
            "name": "Tailored Wool Trench Coat",
            "sku": "SL-OUT-101",
            "category": "Outerwear",
            "price": 249.00,
            "min_stock_level": 12,
            "description": "Double-breasted Italian wool blend trench coat in midnight navy.",
        },
        {
            "product_id": "PRD-1002",
            "name": "Silk Wrap Midi Dress",
            "sku": "SL-DRS-204",
            "category": "Dresses",
            "price": 179.50,
            "min_stock_level": 10,
            "description": "Breathable mulberry silk wrap dress with adjustable waist tie.",
        },
        {
            "product_id": "PRD-1003",
            "name": "Selvedge Slim Indigo Denim",
            "sku": "SL-DNM-309",
            "category": "Denim",
            "price": 135.00,
            "min_stock_level": 15,
            "description": "13oz Japanese selvedge stretch denim with reinforced seams.",
        },
        {
            "product_id": "PRD-1004",
            "name": "Merino Crewneck Knit",
            "sku": "SL-TOP-412",
            "category": "Tops",
            "price": 98.00,
            "min_stock_level": 14,
            "description": "Ultra-fine Australian merino wool sweater for all-season layering.",
        },
        {
            "product_id": "PRD-1005",
            "name": "Italian Leather Chelsea Boots",
            "sku": "SL-FTW-508",
            "category": "Footwear",
            "price": 220.00,
            "min_stock_level": 8,
            "description": "Goodyear-welted full-grain calfskin boots with lugged sole.",
        },
        {
            "product_id": "PRD-1006",
            "name": "Structured Leather Tote",
            "sku": "SL-ACC-615",
            "category": "Accessories",
            "price": 195.00,
            "min_stock_level": 10,
            "description": "Pebbled leather everyday carryall with padded laptop sleeve.",
        },
        {
            "product_id": "PRD-1007",
            "name": "Linen Relaxed Resort Shirt",
            "sku": "SL-TOP-702",
            "category": "Tops",
            "price": 84.00,
            "min_stock_level": 12,
            "description": "Garment-washed European flax linen button-down.",
        },
        {
            "product_id": "PRD-1008",
            "name": "Cashmere Ribbed Scarf",
            "sku": "SL-ACC-819",
            "category": "Accessories",
            "price": 110.00,
            "min_stock_level": 10,
            "description": "100% Grade-A cashmere cold-weather scarf.",
        },
    ]
    for p in products:
        db.create_product(p)

    # 4. Seed Multi-Store Inventory (mix of healthy, low stock, and out of stock)
    initial_stock = [
        ("STR-NYC01", "PRD-1001", 28),
        ("STR-LA02", "PRD-1001", 14),
        ("STR-ATX03", "PRD-1001", 6),   # low
        ("STR-NYC01", "PRD-1002", 4),   # low
        ("STR-LA02", "PRD-1002", 3),    # low -> total 7 < 10
        ("STR-ATX03", "PRD-1002", 0),   # out in ATX
        ("STR-NYC01", "PRD-1003", 32),
        ("STR-LA02", "PRD-1003", 21),
        ("STR-ATX03", "PRD-1003", 18),
        ("STR-NYC01", "PRD-1004", 24),
        ("STR-LA02", "PRD-1004", 19),
        ("STR-ATX03", "PRD-1004", 12),
        ("STR-NYC01", "PRD-1005", 0),   # total 0 -> Out of Stock!
        ("STR-LA02", "PRD-1005", 0),
        ("STR-ATX03", "PRD-1005", 0),
        ("STR-NYC01", "PRD-1006", 5),   # low
        ("STR-LA02", "PRD-1006", 2),    # low -> total 7 < 10
        ("STR-ATX03", "PRD-1006", 0),
        ("STR-NYC01", "PRD-1007", 20),
        ("STR-LA02", "PRD-1007", 25),
        ("STR-ATX03", "PRD-1007", 15),
        ("STR-NYC01", "PRD-1008", 16),
        ("STR-LA02", "PRD-1008", 11),
        ("STR-ATX03", "PRD-1008", 9),
    ]
    for store_id, product_id, qty in initial_stock:
        db.upsert_inventory(store_id, product_id, qty, updated_by="admin")

    # 5. Seed Shipments
    shipments = [
        {
            "shipment_id": "SHP-2001",
            "tracking_number": "TRK-SL-90124",
            "product_id": "PRD-1005",
            "store_id": "STR-NYC01",
            "supplier_name": "Milano Footwear Guild",
            "quantity": 25,
            "status": "shipped",
            "expected_date": "2026-12-18",
            "notes": "Priority air freight replenishment for out-of-stock Chelsea boots.",
            "created_by": "admin",
        },
        {
            "shipment_id": "SHP-2002",
            "tracking_number": "TRK-SL-90125",
            "product_id": "PRD-1002",
            "store_id": "STR-LA02",
            "supplier_name": "Como Silk Textiles",
            "quantity": 30,
            "status": "pending",
            "expected_date": "2026-12-21",
            "notes": "Seasonal resort restock.",
            "created_by": "manager",
        },
        {
            "shipment_id": "SHP-2003",
            "tracking_number": "TRK-SL-90110",
            "product_id": "PRD-1003",
            "store_id": "STR-ATX03",
            "supplier_name": "Okayama Mills Co.",
            "quantity": 20,
            "status": "delivered",
            "expected_date": "2026-12-12",
            "notes": "Delivered and verified at Austin receiving dock.",
            "created_by": "admin",
        },
    ]
    for sh in shipments:
        db.create_shipment(sh)

    # 6. Seed Stock Movements
    movements = [
        {
            "movement_id": generate_id("MOV"),
            "product_id": "PRD-1003",
            "store_id": "STR-ATX03",
            "movement_type": "shipment_received",
            "quantity_change": 20,
            "previous_quantity": 0,
            "new_quantity": 20,
            "reason": "Shipment TRK-SL-90110 delivered",
            "performed_by": "admin",
            "created_at": utc_now_iso(),
        },
        {
            "movement_id": generate_id("MOV"),
            "product_id": "PRD-1005",
            "store_id": "STR-NYC01",
            "movement_type": "sale",
            "quantity_change": -6,
            "previous_quantity": 6,
            "new_quantity": 0,
            "reason": "Weekend flagship retail sales",
            "performed_by": "manager",
            "created_at": utc_now_iso(),
        },
    ]
    for m in movements:
        db.create_stock_movement(m)

    # 7. Seed Initial Notifications
    notifications = [
        {
            "notification_id": generate_id("NTF"),
            "title": "Out of Stock: Italian Leather Chelsea Boots",
            "message": "SKU SL-FTW-508 has 0 units across stores (NYC-01, LA-02, ATX-03). Incoming shipment TRK-SL-90124 is in transit.",
            "severity": "danger",
            "category": "out_of_stock",
            "product_id": "PRD-1005",
            "store_id": "STR-NYC01",
            "sns_sent": False,
            "is_read": False,
        },
        {
            "notification_id": generate_id("NTF"),
            "title": "Low Stock Alert: Silk Wrap Midi Dress",
            "message": "SKU SL-DRS-204 total stock is 7 units, below minimum threshold of 10.",
            "severity": "warning",
            "category": "low_stock",
            "product_id": "PRD-1002",
            "store_id": "STR-NYC01",
            "sns_sent": False,
            "is_read": False,
        },
        {
            "notification_id": generate_id("NTF"),
            "title": "Low Stock Alert: Structured Leather Tote",
            "message": "SKU SL-ACC-615 total stock is 7 units, below minimum threshold of 10.",
            "severity": "warning",
            "category": "low_stock",
            "product_id": "PRD-1006",
            "store_id": "STR-LA02",
            "sns_sent": False,
            "is_read": False,
        },
    ]
    for n in notifications:
        db.create_notification(n)
