"""Shipment tracking and delivery fulfillment routes."""

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for

from models.entities import VALID_SHIPMENT_STATUSES, generate_id, utc_now_iso
from services.auth_service import login_required
from services.inventory_service import update_shipment_status

shipments_bp = Blueprint("shipments", __name__, url_prefix="/shipments")


@shipments_bp.route("/")
@login_required
def index():
    db = current_app.extensions["db"]
    status_filter = request.args.get("status", "").strip().lower()
    raw_shipments = db.list_shipments(status=status_filter)
    products = db.list_products()
    stores = db.list_stores()

    product_map = {p["product_id"]: p for p in products}
    store_map = {s["store_id"]: s for s in stores}

    enriched = []
    for sh in raw_shipments:
        p = product_map.get(sh["product_id"], {})
        s = store_map.get(sh["store_id"], {})
        enriched.append(
            {
                **sh,
                "product_name": p.get("name", sh["product_id"]),
                "sku": p.get("sku", ""),
                "store_name": s.get("name", sh["store_id"]),
                "store_code": s.get("code", ""),
            }
        )

    all_shipments = db.list_shipments()
    counts = {
        "all": len(all_shipments),
        "pending": sum(1 for s in all_shipments if s["status"] == "pending"),
        "shipped": sum(1 for s in all_shipments if s["status"] == "shipped"),
        "delivered": sum(1 for s in all_shipments if s["status"] == "delivered"),
    }

    return render_template(
        "shipments/index.html",
        shipments=enriched,
        products=products,
        stores=stores,
        selected_status=status_filter,
        counts=counts,
    )


@shipments_bp.route("/create", methods=["POST"])
@login_required
def create():
    db = current_app.extensions["db"]
    product_id = request.form.get("product_id", "").strip()
    store_id = request.form.get("store_id", "").strip()
    supplier_name = request.form.get("supplier_name", "").strip()
    quantity_raw = request.form.get("quantity", "").strip()
    tracking_number = request.form.get("tracking_number", "").strip().upper()
    status = request.form.get("status", "pending").strip().lower()
    expected_date = request.form.get("expected_date", "").strip()
    notes = request.form.get("notes", "").strip()

    if not product_id or not store_id or not supplier_name or not quantity_raw:
        flash("Product, destination store, supplier, and quantity are required.", "danger")
        return redirect(url_for("shipments.index"))

    if not db.get_product(product_id) or not db.get_store(store_id):
        flash("Selected product or store does not exist.", "danger")
        return redirect(url_for("shipments.index"))

    try:
        quantity = int(quantity_raw)
        if quantity <= 0:
            raise ValueError("Quantity must be positive.")
    except ValueError:
        flash("Shipment quantity must be a positive whole number.", "danger")
        return redirect(url_for("shipments.index"))

    if status not in VALID_SHIPMENT_STATUSES or status == "delivered":
        status = "pending"

    if not tracking_number:
        tracking_number = generate_id("TRK-SL")

    shipment_id = generate_id("SHP")
    now = utc_now_iso()
    db.create_shipment(
        {
            "shipment_id": shipment_id,
            "tracking_number": tracking_number,
            "product_id": product_id,
            "store_id": store_id,
            "supplier_name": supplier_name,
            "quantity": quantity,
            "status": status,
            "expected_date": expected_date,
            "notes": notes,
            "created_by": session.get("username", "system"),
            "created_at": now,
            "updated_at": now,
        }
    )
    flash(f"Shipment {tracking_number} created ({status.title()}).", "success")
    return redirect(url_for("shipments.index"))


@shipments_bp.route("/<shipment_id>/status", methods=["POST"])
@login_required
def update_status(shipment_id: str):
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]
    new_status = request.form.get("status", "").strip().lower()

    try:
        updated = update_shipment_status(
            db=db,
            sns_service=sns_service,
            shipment_id=shipment_id,
            new_status=new_status,
            performed_by=session.get("username", "system"),
        )
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("shipments.index"))

    if updated["status"] == "delivered":
        flash(
            f"Shipment {updated['tracking_number']} marked Delivered! Store inventory has been restocked.",
            "success",
        )
    else:
        flash(
            f"Shipment {updated['tracking_number']} updated to {updated['status'].title()}.",
            "success",
        )
    return redirect(url_for("shipments.index"))
