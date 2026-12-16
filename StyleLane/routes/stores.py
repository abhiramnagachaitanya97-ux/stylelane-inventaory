"""Store management and inter-store stock transfer routes."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from models.entities import generate_id, utc_now_iso
from services.auth_service import login_required, roles_required
from services.inventory_service import get_enriched_inventory, transfer_stock

stores_bp = Blueprint("stores", __name__, url_prefix="/stores")


@stores_bp.route("/")
@login_required
def index():
    db = current_app.extensions["db"]
    stores = db.list_stores()
    products = db.list_products()
    selected_store_id = request.args.get("store_id", "").strip()
    if not selected_store_id and stores:
        selected_store_id = stores[0]["store_id"]

    # Compute store totals
    all_inventory = get_enriched_inventory(db)
    store_summaries = []
    for store in stores:
        items = [r for r in all_inventory if r["store_id"] == store["store_id"]]
        total_units = sum(i["quantity"] for i in items)
        total_value = round(sum(i["stock_value"] for i in items), 2)
        low_count = sum(1 for i in items if i["stock_status"] == "low_stock")
        out_count = sum(1 for i in items if i["stock_status"] == "out_of_stock")
        store_summaries.append(
            {
                **store,
                "total_units": total_units,
                "total_value": total_value,
                "low_count": low_count,
                "out_count": out_count,
            }
        )

    selected_store = db.get_store(selected_store_id) if selected_store_id else None
    store_inventory = (
        [r for r in all_inventory if r["store_id"] == selected_store_id]
        if selected_store
        else []
    )

    return render_template(
        "stores/index.html",
        stores=store_summaries,
        products=products,
        selected_store=selected_store,
        store_inventory=store_inventory,
    )


@stores_bp.route("/create", methods=["POST"])
@roles_required("admin")
def create():
    db = current_app.extensions["db"]
    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip().upper()
    location = request.form.get("location", "").strip()
    manager_name = request.form.get("manager_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()

    if not name or not code or not location:
        flash("Store name, store code, and location are required.", "danger")
        return redirect(url_for("stores.index"))

    if db.get_store_by_code(code):
        flash(f"Store code '{code}' already exists.", "danger")
        return redirect(url_for("stores.index"))

    store_id = generate_id("STR")
    db.create_store(
        {
            "store_id": store_id,
            "name": name,
            "code": code,
            "location": location,
            "manager_name": manager_name,
            "phone": phone,
            "email": email,
            "status": "active",
            "created_at": utc_now_iso(),
        }
    )
    flash(f"Store '{name}' ({code}) created successfully.", "success")
    return redirect(url_for("stores.index", store_id=store_id))


@stores_bp.route("/<store_id>/edit", methods=["POST"])
@roles_required("admin")
def edit(store_id: str):
    db = current_app.extensions["db"]
    existing = db.get_store(store_id)
    if not existing:
        flash("Store not found.", "danger")
        return redirect(url_for("stores.index"))

    name = request.form.get("name", "").strip()
    code = request.form.get("code", "").strip().upper()
    location = request.form.get("location", "").strip()
    manager_name = request.form.get("manager_name", "").strip()
    phone = request.form.get("phone", "").strip()
    email = request.form.get("email", "").strip()
    status = request.form.get("status", "active").strip()

    if not name or not code or not location:
        flash("Store name, code, and location are required.", "danger")
        return redirect(url_for("stores.index", store_id=store_id))

    code_owner = db.get_store_by_code(code)
    if code_owner and code_owner["store_id"] != store_id:
        flash(f"Store code '{code}' is already used by another store.", "danger")
        return redirect(url_for("stores.index", store_id=store_id))

    db.update_store(
        store_id,
        {
            "name": name,
            "code": code,
            "location": location,
            "manager_name": manager_name,
            "phone": phone,
            "email": email,
            "status": status if status in {"active", "inactive"} else "active",
        },
    )
    flash(f"Store '{name}' updated successfully.", "success")
    return redirect(url_for("stores.index", store_id=store_id))


@stores_bp.route("/transfer", methods=["POST"])
@login_required
def transfer():
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]

    from_store_id = request.form.get("from_store_id", "").strip()
    to_store_id = request.form.get("to_store_id", "").strip()
    product_id = request.form.get("product_id", "").strip()
    quantity_raw = request.form.get("quantity", "").strip()
    reason = request.form.get("reason", "").strip()

    if not from_store_id or not to_store_id or not product_id or not quantity_raw:
        flash("Source store, destination store, product, and quantity are required.", "danger")
        return redirect(url_for("stores.index"))

    try:
        qty = int(quantity_raw)
        result = transfer_stock(
            db=db,
            sns_service=sns_service,
            from_store_id=from_store_id,
            to_store_id=to_store_id,
            product_id=product_id,
            quantity=qty,
            reason=reason,
            performed_by=session.get("username", "system"),
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("stores.index", store_id=from_store_id))

    msg = f"Transferred {qty} units successfully."
    if result.get("alert"):
        msg += f" Notice: {result['alert']['title']}."
    flash(msg, "success")
    return redirect(url_for("stores.index", store_id=to_store_id))
