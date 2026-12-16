"""Inventory management routes (store-wise stock, adjustments, low/out-of-stock, movements)."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from services.auth_service import login_required
from services.inventory_service import adjust_stock, get_enriched_inventory

inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


@inventory_bp.route("/")
@login_required
def index():
    db = current_app.extensions["db"]
    store_id = request.args.get("store_id", "").strip()
    status_filter = request.args.get("status", "").strip()
    search = request.args.get("search", "").strip()

    stores = db.list_stores()
    products = db.list_products()
    inventory_rows = get_enriched_inventory(
        db,
        store_id=store_id or None,
        status_filter=status_filter,
        search=search,
    )

    all_rows = get_enriched_inventory(db)
    low_stock_count = sum(1 for r in all_rows if r["stock_status"] == "low_stock")
    out_of_stock_count = sum(1 for r in all_rows if r["stock_status"] == "out_of_stock")

    raw_movements = db.list_stock_movements(limit=40, store_id=store_id or None)
    product_map = {p["product_id"]: p for p in products}
    store_map = {s["store_id"]: s for s in stores}
    movements = []
    for m in raw_movements:
        p = product_map.get(m["product_id"], {})
        s = store_map.get(m["store_id"], {})
        t = store_map.get(m.get("target_store_id"), {}) if m.get("target_store_id") else {}
        movements.append(
            {
                **m,
                "product_name": p.get("name", m["product_id"]),
                "sku": p.get("sku", ""),
                "store_name": s.get("name", m["store_id"]),
                "store_code": s.get("code", ""),
                "target_store_code": t.get("code", ""),
            }
        )

    return render_template(
        "inventory/index.html",
        inventory_rows=inventory_rows,
        stores=stores,
        products=products,
        movements=movements,
        selected_store_id=store_id,
        selected_status=status_filter,
        search=search,
        low_stock_count=low_stock_count,
        out_of_stock_count=out_of_stock_count,
    )


@inventory_bp.route("/adjust", methods=["POST"])
@login_required
def adjust():
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]

    store_id = request.form.get("store_id", "").strip()
    product_id = request.form.get("product_id", "").strip()
    mode = request.form.get("mode", "set").strip()
    qty_raw = request.form.get("quantity", "").strip()
    movement_type = request.form.get("movement_type", "adjustment").strip()
    reason = request.form.get("reason", "").strip()

    if not store_id or not product_id or not qty_raw:
        flash("Store, product, and quantity are required.", "danger")
        return redirect(url_for("inventory.index"))

    try:
        qty_val = int(qty_raw)
    except ValueError:
        flash("Quantity must be a whole number.", "danger")
        return redirect(url_for("inventory.index"))

    try:
        if mode == "add":
            result = adjust_stock(
                db, sns_service, store_id, product_id,
                delta=qty_val, movement_type=movement_type or "restock",
                reason=reason, performed_by=session.get("username", "system"),
            )
        elif mode == "subtract":
            result = adjust_stock(
                db, sns_service, store_id, product_id,
                delta=-abs(qty_val), movement_type=movement_type or "sale",
                reason=reason, performed_by=session.get("username", "system"),
            )
        else:
            result = adjust_stock(
                db, sns_service, store_id, product_id,
                new_quantity=qty_val, movement_type=movement_type or "adjustment",
                reason=reason, performed_by=session.get("username", "system"),
            )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("inventory.index"))

    msg = f"Inventory updated to {result['inventory']['quantity']} units."
    if result.get("alert"):
        msg += f" Alert triggered: {result['alert']['title']}."
    flash(msg, "success")
    return redirect(url_for("inventory.index", store_id=store_id))
