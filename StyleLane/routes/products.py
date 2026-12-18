"""Product management routes (catalog, search, add, edit, delete)."""

from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, session, url_for

from models.entities import VALID_CATEGORIES, generate_id, utc_now_iso
from services.auth_service import login_required, roles_required
from services.inventory_service import adjust_stock, get_enriched_products, get_product_detail

products_bp = Blueprint("products", __name__, url_prefix="/products")


@products_bp.route("/")
@login_required
def index():
    db = current_app.extensions["db"]
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    products = get_enriched_products(db, search=search, category=category)
    stores = db.list_stores()
    return render_template(
        "products/index.html",
        products=products,
        stores=stores,
        categories=VALID_CATEGORIES,
        search=search,
        selected_category=category,
    )


@products_bp.route("/create", methods=["POST"])
@login_required
def create():
    db = current_app.extensions["db"]
    sns_service = current_app.extensions["sns"]
    s3_service = current_app.extensions["s3"]

    name = request.form.get("name", "").strip()
    sku = request.form.get("sku", "").strip().upper()
    category = request.form.get("category", "").strip()
    price_raw = request.form.get("price", "").strip()
    min_stock_raw = request.form.get("min_stock_level", "10").strip()
    description = request.form.get("description", "").strip()
    initial_store_id = request.form.get("initial_store_id", "").strip()
    initial_qty_raw = request.form.get("initial_quantity", "0").strip()

    if not name or not sku or not category or not price_raw:
        flash("Product name, SKU, category, and price are required.", "danger")
        return redirect(url_for("products.index"))

    if db.get_product_by_sku(sku):
        flash(f"A product with SKU '{sku}' already exists.", "danger")
        return redirect(url_for("products.index"))

    try:
        price = float(price_raw)
        min_stock_level = int(min_stock_raw)
        initial_qty = int(initial_qty_raw or 0)
        if price < 0 or min_stock_level < 0 or initial_qty < 0:
            raise ValueError("Numeric values cannot be negative.")
    except ValueError:
        flash("Please enter valid non-negative numbers for price, minimum stock, and quantity.", "danger")
        return redirect(url_for("products.index"))

    image_url = ""
    image_file = request.files.get("image")
    if image_file and image_file.filename:
        if session.get("role") != "admin":
            flash("Only administrators can upload custom product images.", "danger")
            return redirect(url_for("products.index")), 403
        try:
            image_url = s3_service.upload_product_image(image_file)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("products.index"))

    product_id = generate_id("PRD")
    now = utc_now_iso()
    db.create_product(
        {
            "product_id": product_id,
            "name": name,
            "sku": sku,
            "category": category,
            "price": price,
            "min_stock_level": min_stock_level,
            "description": description,
            "image_url": image_url,
            "created_at": now,
            "updated_at": now,
        }
    )

    if initial_store_id and initial_qty > 0:
        try:
            adjust_stock(
                db=db,
                sns_service=sns_service,
                store_id=initial_store_id,
                product_id=product_id,
                new_quantity=initial_qty,
                movement_type="initial",
                reason="Initial product stock",
                performed_by=session.get("username", "system"),
            )
        except ValueError as exc:
            flash(f"Product created, but initial stock failed: {exc}", "warning")
            return redirect(url_for("products.index"))

    flash(f"Product '{name}' ({sku}) added successfully.", "success")
    return redirect(url_for("products.index"))


@products_bp.route("/<product_id>/edit", methods=["POST"])
@login_required
def edit(product_id: str):
    db = current_app.extensions["db"]
    s3_service = current_app.extensions["s3"]

    existing = db.get_product(product_id)
    if not existing:
        flash("Product not found.", "danger")
        return redirect(url_for("products.index"))

    name = request.form.get("name", "").strip()
    sku = request.form.get("sku", "").strip().upper()
    category = request.form.get("category", "").strip()
    price_raw = request.form.get("price", "").strip()
    min_stock_raw = request.form.get("min_stock_level", "").strip()
    description = request.form.get("description", "").strip()

    if not name or not sku or not category or not price_raw or not min_stock_raw:
        flash("All required product fields must be filled.", "danger")
        return redirect(url_for("products.index"))

    sku_owner = db.get_product_by_sku(sku)
    if sku_owner and sku_owner["product_id"] != product_id:
        flash(f"SKU '{sku}' is already assigned to another product.", "danger")
        return redirect(url_for("products.index"))

    try:
        price = float(price_raw)
        min_stock_level = int(min_stock_raw)
        if price < 0 or min_stock_level < 0:
            raise ValueError("Values cannot be negative.")
    except ValueError:
        flash("Price and minimum stock level must be valid non-negative numbers.", "danger")
        return redirect(url_for("products.index"))

    updates = {
        "name": name,
        "sku": sku,
        "category": category,
        "price": price,
        "min_stock_level": min_stock_level,
        "description": description,
    }

    image_file = request.files.get("image")
    if image_file and image_file.filename:
        if session.get("role") != "admin":
            flash("Only administrators can upload custom product images.", "danger")
            return redirect(url_for("products.index")), 403
        try:
            updates["image_url"] = s3_service.upload_product_image(image_file)
        except ValueError as exc:
            flash(str(exc), "danger")
            return redirect(url_for("products.index"))

    db.update_product(product_id, updates)
    flash(f"Product '{name}' updated successfully.", "success")
    return redirect(url_for("products.index"))


@products_bp.route("/<product_id>")
@login_required
def detail(product_id: str):
    db = current_app.extensions["db"]
    product = get_product_detail(db, product_id)
    if not product:
        abort(404)
    return render_template(
        "products/detail.html",
        product=product,
        categories=VALID_CATEGORIES,
    )


@products_bp.route("/<product_id>/upload-image", methods=["POST"])
@roles_required("admin")
def upload_image(product_id: str):
    db = current_app.extensions["db"]
    s3_service = current_app.extensions["s3"]

    product = db.get_product(product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("products.index"))

    image_file = request.files.get("image")
    if not image_file or not image_file.filename:
        flash("Please choose an image file to upload.", "warning")
        return redirect(url_for("products.detail", product_id=product_id))

    try:
        image_url = s3_service.upload_product_image(image_file)
    except ValueError as exc:
        flash(str(exc), "danger")
        return redirect(url_for("products.detail", product_id=product_id))

    db.update_product(product_id, {"image_url": image_url})
    flash("Product image uploaded successfully.", "success")
    return redirect(url_for("products.detail", product_id=product_id))


@products_bp.route("/<product_id>/delete", methods=["POST"])
@roles_required("admin")
def delete(product_id: str):
    db = current_app.extensions["db"]
    product = db.get_product(product_id)
    if not product:
        flash("Product not found.", "danger")
        return redirect(url_for("products.index"))

    db.delete_product(product_id)
    flash(f"Product '{product['name']}' deleted.", "info")
    return redirect(url_for("products.index"))
