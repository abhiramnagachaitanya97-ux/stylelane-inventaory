"""Business logic for inventory, transfers, shipments, alerts, and dashboard analytics."""

from collections import defaultdict
from typing import Optional

from models.entities import generate_id, utc_now_iso
from services.image_service import get_image_source_meta


def classify_stock_status(quantity: int, min_stock_level: int) -> str:
    """Return 'out_of_stock', 'low_stock', or 'in_stock'."""
    if quantity <= 0:
        return "out_of_stock"
    if quantity <= min_stock_level:
        return "low_stock"
    return "in_stock"


def create_and_dispatch_notification(
    db,
    sns_service,
    title: str,
    message: str,
    severity: str = "info",
    category: str = "system",
    product_id: Optional[str] = None,
    store_id: Optional[str] = None,
    send_sns: bool = True,
) -> dict:
    """Persist an in-app notification and optionally dispatch to Amazon SNS."""
    sns_result = {"sns_sent": False, "message_id": "", "status": "Skipped"}
    if send_sns and sns_service is not None:
        sns_result = sns_service.publish_alert(
            subject=f"[StyleLane] {title}",
            message=message,
            attributes={"category": category, "severity": severity},
        )

    notification = {
        "notification_id": generate_id("NTF"),
        "title": title,
        "message": message,
        "severity": severity,
        "category": category,
        "product_id": product_id,
        "store_id": store_id,
        "sns_sent": sns_result["sns_sent"],
        "sns_message_id": sns_result.get("message_id", ""),
        "is_read": False,
        "created_at": utc_now_iso(),
    }
    return db.create_notification(notification)


def _evaluate_and_alert_stock(
    db, sns_service, product: dict, store: dict, new_qty: int
) -> Optional[dict]:
    """Trigger an alert if store stock or global stock hits low/out-of-stock."""
    min_level = int(product.get("min_stock_level", 10))
    if new_qty <= 0:
        return create_and_dispatch_notification(
            db=db,
            sns_service=sns_service,
            title=f"Out of Stock: {product['name']} ({store['code']})",
            message=(
                f"Product {product['name']} (SKU: {product['sku']}) is OUT OF STOCK "
                f"at {store['name']} ({store['code']}). Minimum threshold is {min_level} units."
            ),
            severity="danger",
            category="out_of_stock",
            product_id=product["product_id"],
            store_id=store["store_id"],
            send_sns=True,
        )
    if new_qty <= min_level:
        return create_and_dispatch_notification(
            db=db,
            sns_service=sns_service,
            title=f"Low Stock Alert: {product['name']} ({store['code']})",
            message=(
                f"Product {product['name']} (SKU: {product['sku']}) dropped to {new_qty} units "
                f"at {store['name']} ({store['code']}) (min threshold: {min_level})."
            ),
            severity="warning",
            category="low_stock",
            product_id=product["product_id"],
            store_id=store["store_id"],
            send_sns=True,
        )
    return None


def get_enriched_products(db, search: str = "", category: str = "") -> list[dict]:
    """Return products enriched with total available quantity and stock status."""
    products = db.list_products(search=search, category=category)
    stores = {s["store_id"]: s for s in db.list_stores()}
    inventory_rows = db.list_inventory()

    qty_by_product = defaultdict(int)
    breakdown_by_product = defaultdict(list)
    for row in inventory_rows:
        pid = row["product_id"]
        qty = int(row.get("quantity", 0))
        qty_by_product[pid] += qty
        store = stores.get(row["store_id"])
        if store:
            breakdown_by_product[pid].append(
                {
                    "store_id": store["store_id"],
                    "store_name": store["name"],
                    "store_code": store["code"],
                    "quantity": qty,
                }
            )

    enriched = []
    for p in products:
        total_qty = qty_by_product[p["product_id"]]
        min_lvl = int(p.get("min_stock_level", 10))
        img_meta = get_image_source_meta(
            name=p.get("name", ""),
            category=p.get("category", ""),
            image_url=p.get("image_url", ""),
        )
        item = dict(p)
        item["total_quantity"] = total_qty
        item["stock_value"] = round(total_qty * float(p.get("price", 0)), 2)
        item["stock_status"] = classify_stock_status(total_qty, min_lvl)
        item["store_breakdown"] = breakdown_by_product[p["product_id"]]
        item["display_image_url"] = img_meta["url"]
        item["image_source"] = img_meta["source"]
        item["image_source_label"] = img_meta["label"]
        enriched.append(item)
    return enriched


def get_product_detail(db, product_id: str) -> Optional[dict]:
    """Return a single enriched product with full store inventory and recent movements."""
    product = db.get_product(product_id)
    if not product:
        return None

    stores = db.list_stores()
    store_map = {s["store_id"]: s for s in stores}
    inv_by_store = {
        row["store_id"]: row for row in db.list_inventory(product_id=product_id)
    }

    min_lvl = int(product.get("min_stock_level", 10))
    price = float(product.get("price", 0))
    store_rows = []
    total_qty = 0
    for store in stores:
        inv = inv_by_store.get(store["store_id"])
        qty = int(inv["quantity"]) if inv else 0
        total_qty += qty
        store_rows.append(
            {
                "store_id": store["store_id"],
                "store_name": store["name"],
                "store_code": store["code"],
                "location": store["location"],
                "quantity": qty,
                "stock_value": round(qty * price, 2),
                "stock_status": classify_stock_status(qty, min_lvl),
                "updated_at": inv["updated_at"] if inv else product["created_at"],
            }
        )

    raw_movements = db.list_stock_movements(limit=25, product_id=product_id)
    movements = []
    for m in raw_movements:
        st = store_map.get(m["store_id"], {})
        tgt = store_map.get(m.get("target_store_id"), {}) if m.get("target_store_id") else {}
        movements.append(
            {
                **m,
                "store_name": st.get("name", m["store_id"]),
                "store_code": st.get("code", ""),
                "target_store_code": tgt.get("code", ""),
            }
        )

    img_meta = get_image_source_meta(
        name=product.get("name", ""),
        category=product.get("category", ""),
        image_url=product.get("image_url", ""),
    )

    return {
        **product,
        "total_quantity": total_qty,
        "stock_value": round(total_qty * price, 2),
        "stock_status": classify_stock_status(total_qty, min_lvl),
        "display_image_url": img_meta["url"],
        "image_source": img_meta["source"],
        "image_source_label": img_meta["label"],
        "store_rows": store_rows,
        "movements": movements,
    }


def get_enriched_inventory(
    db, store_id: Optional[str] = None, status_filter: str = "", search: str = ""
) -> list[dict]:
    """Return full store-by-product inventory matrix with stock status flags."""
    stores = db.list_stores()
    if store_id:
        stores = [s for s in stores if s["store_id"] == store_id]
    products = db.list_products(search=search)

    inv_map = {
        (row["store_id"], row["product_id"]): row for row in db.list_inventory(store_id=store_id)
    }

    rows = []
    for store in stores:
        for product in products:
            inv = inv_map.get((store["store_id"], product["product_id"]))
            qty = int(inv["quantity"]) if inv else 0
            min_lvl = int(product.get("min_stock_level", 10))
            status = classify_stock_status(qty, min_lvl)
            if status_filter and status != status_filter:
                continue
            rows.append(
                {
                    "store_id": store["store_id"],
                    "store_name": store["name"],
                    "store_code": store["code"],
                    "product_id": product["product_id"],
                    "product_name": product["name"],
                    "sku": product["sku"],
                    "category": product["category"],
                    "price": float(product["price"]),
                    "min_stock_level": min_lvl,
                    "quantity": qty,
                    "stock_value": round(qty * float(product["price"]), 2),
                    "stock_status": status,
                    "updated_at": inv["updated_at"] if inv else product["created_at"],
                    "updated_by": inv["updated_by"] if inv else "—",
                }
            )
    return rows


def adjust_stock(
    db,
    sns_service,
    store_id: str,
    product_id: str,
    new_quantity: Optional[int] = None,
    delta: Optional[int] = None,
    movement_type: str = "adjustment",
    reason: str = "",
    performed_by: str = "system",
) -> dict:
    """Update stock for a product in a store, log movement, and trigger alerts if needed."""
    store = db.get_store(store_id)
    if not store:
        raise ValueError("Selected store does not exist.")
    product = db.get_product(product_id)
    if not product:
        raise ValueError("Selected product does not exist.")

    existing = db.get_inventory_item(store_id, product_id)
    prev_qty = int(existing["quantity"]) if existing else 0

    if new_quantity is not None:
        target_qty = int(new_quantity)
    elif delta is not None:
        target_qty = prev_qty + int(delta)
    else:
        raise ValueError("Either a new quantity or adjustment delta is required.")

    if target_qty < 0:
        raise ValueError("Stock quantity cannot be negative.")

    updated = db.upsert_inventory(store_id, product_id, target_qty, updated_by=performed_by)
    qty_change = target_qty - prev_qty

    db.create_stock_movement(
        {
            "movement_id": generate_id("MOV"),
            "product_id": product_id,
            "store_id": store_id,
            "movement_type": movement_type,
            "quantity_change": qty_change,
            "previous_quantity": prev_qty,
            "new_quantity": target_qty,
            "reason": reason or f"Stock {movement_type}",
            "performed_by": performed_by,
            "created_at": utc_now_iso(),
        }
    )

    alert = _evaluate_and_alert_stock(db, sns_service, product, store, target_qty)
    return {"inventory": updated, "alert": alert}


def transfer_stock(
    db,
    sns_service,
    from_store_id: str,
    to_store_id: str,
    product_id: str,
    quantity: int,
    reason: str = "",
    performed_by: str = "system",
) -> dict:
    """Transfer stock units from one store to another with full audit logging."""
    qty = int(quantity)
    if qty <= 0:
        raise ValueError("Transfer quantity must be greater than zero.")
    if from_store_id == to_store_id:
        raise ValueError("Source and destination stores must be different.")

    from_store = db.get_store(from_store_id)
    to_store = db.get_store(to_store_id)
    product = db.get_product(product_id)
    if not from_store or not to_store:
        raise ValueError("Both source and destination stores must exist.")
    if not product:
        raise ValueError("Selected product does not exist.")

    src_item = db.get_inventory_item(from_store_id, product_id)
    src_prev = int(src_item["quantity"]) if src_item else 0
    if src_prev < qty:
        raise ValueError(
            f"Insufficient stock in {from_store['name']} ({src_prev} available, {qty} requested)."
        )

    dst_item = db.get_inventory_item(to_store_id, product_id)
    dst_prev = int(dst_item["quantity"]) if dst_item else 0

    src_new = src_prev - qty
    dst_new = dst_prev + qty

    db.upsert_inventory(from_store_id, product_id, src_new, updated_by=performed_by)
    db.upsert_inventory(to_store_id, product_id, dst_new, updated_by=performed_by)

    transfer_note = reason.strip() or f"Transfer {from_store['code']} → {to_store['code']}"
    now = utc_now_iso()

    db.create_stock_movement(
        {
            "movement_id": generate_id("MOV"),
            "product_id": product_id,
            "store_id": from_store_id,
            "target_store_id": to_store_id,
            "movement_type": "transfer_out",
            "quantity_change": -qty,
            "previous_quantity": src_prev,
            "new_quantity": src_new,
            "reason": transfer_note,
            "performed_by": performed_by,
            "created_at": now,
        }
    )
    db.create_stock_movement(
        {
            "movement_id": generate_id("MOV"),
            "product_id": product_id,
            "store_id": to_store_id,
            "target_store_id": from_store_id,
            "movement_type": "transfer_in",
            "quantity_change": qty,
            "previous_quantity": dst_prev,
            "new_quantity": dst_new,
            "reason": transfer_note,
            "performed_by": performed_by,
            "created_at": now,
        }
    )

    alert = _evaluate_and_alert_stock(db, sns_service, product, from_store, src_new)
    return {
        "from_quantity": src_new,
        "to_quantity": dst_new,
        "alert": alert,
    }


def update_shipment_status(
    db, sns_service, shipment_id: str, new_status: str, performed_by: str = "system"
) -> dict:
    """Update shipment status; auto-restock store inventory when delivered."""
    shipment = db.get_shipment(shipment_id)
    if not shipment:
        raise ValueError("Shipment not found.")

    allowed_statuses = {"pending", "shipped", "delivered"}
    target_status = new_status.strip().lower()
    if target_status not in allowed_statuses:
        raise ValueError("Invalid shipment status.")

    current_status = shipment["status"].lower()
    if current_status == "delivered":
        raise ValueError("Delivered shipments cannot be modified.")

    updated = db.update_shipment(shipment_id, {"status": target_status})

    product = db.get_product(shipment["product_id"])
    store = db.get_store(shipment["store_id"])

    if target_status == "delivered" and product and store:
        existing = db.get_inventory_item(store["store_id"], product["product_id"])
        prev_qty = int(existing["quantity"]) if existing else 0
        new_qty = prev_qty + int(shipment["quantity"])
        db.upsert_inventory(
            store["store_id"], product["product_id"], new_qty, updated_by=performed_by
        )
        db.create_stock_movement(
            {
                "movement_id": generate_id("MOV"),
                "product_id": product["product_id"],
                "store_id": store["store_id"],
                "movement_type": "shipment_received",
                "quantity_change": int(shipment["quantity"]),
                "previous_quantity": prev_qty,
                "new_quantity": new_qty,
                "reason": f"Shipment {shipment['tracking_number']} delivered",
                "performed_by": performed_by,
                "created_at": utc_now_iso(),
            }
        )
        create_and_dispatch_notification(
            db=db,
            sns_service=sns_service,
            title=f"Shipment Delivered: {shipment['tracking_number']}",
            message=(
                f"{shipment['quantity']} units of {product['name']} received at "
                f"{store['name']} ({store['code']}). New store stock: {new_qty}."
            ),
            severity="success",
            category="shipment",
            product_id=product["product_id"],
            store_id=store["store_id"],
            send_sns=True,
        )

    return updated


def get_dashboard_summary(db) -> dict:
    """Compute KPI metrics, interactive chart series, and recent activities."""
    enriched_products = get_enriched_products(db)
    stores = db.list_stores()
    shipments = db.list_shipments()
    movements = db.list_stock_movements(limit=10)
    notifications = db.list_notifications(unread_only=True, limit=50)

    product_map = {p["product_id"]: p for p in enriched_products}
    store_map = {s["store_id"]: s for s in stores}

    total_products = len(enriched_products)
    total_inventory = sum(p["total_quantity"] for p in enriched_products)
    total_value = round(sum(p["stock_value"] for p in enriched_products), 2)
    low_stock_products = [p for p in enriched_products if p["stock_status"] == "low_stock"]
    out_of_stock_products = [p for p in enriched_products if p["stock_status"] == "out_of_stock"]
    healthy_count = sum(1 for p in enriched_products if p["stock_status"] == "in_stock")
    active_stores = [s for s in stores if s.get("status", "active") == "active"]
    pending_shipments = [s for s in shipments if s.get("status") in {"pending", "shipped"}]

    # Category chart aggregation
    cat_units = defaultdict(int)
    for p in enriched_products:
        cat_units[p["category"]] += p["total_quantity"]

    # Store inventory chart aggregation
    store_units = {s["name"]: 0 for s in stores}
    for inv in db.list_inventory():
        store = store_map.get(inv["store_id"])
        if store:
            store_units[store["name"]] = store_units.get(store["name"], 0) + int(inv["quantity"])

    # Enrich recent movements
    recent_activities = []
    for m in movements:
        prod = product_map.get(m["product_id"], {})
        st = store_map.get(m["store_id"], {})
        recent_activities.append(
            {
                **m,
                "product_name": prod.get("name", m["product_id"]),
                "sku": prod.get("sku", ""),
                "store_name": st.get("name", m["store_id"]),
                "store_code": st.get("code", ""),
            }
        )

    urgent_items = out_of_stock_products + low_stock_products

    return {
        "total_products": total_products,
        "total_inventory": total_inventory,
        "total_value": total_value,
        "low_stock_count": len(low_stock_products),
        "out_of_stock_count": len(out_of_stock_products),
        "healthy_count": healthy_count,
        "total_stores": len(active_stores),
        "pending_shipments_count": len(pending_shipments),
        "unread_notifications_count": len(notifications),
        "category_chart": {
            "labels": list(cat_units.keys()),
            "values": list(cat_units.values()),
        },
        "store_chart": {
            "labels": list(store_units.keys()),
            "values": list(store_units.values()),
        },
        "stock_health_chart": {
            "labels": ["Healthy Stock", "Low Stock", "Out of Stock"],
            "values": [healthy_count, len(low_stock_products), len(out_of_stock_products)],
        },
        "recent_activities": recent_activities,
        "urgent_items": urgent_items[:6],
    }
