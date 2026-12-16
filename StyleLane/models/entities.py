"""Domain models and validation helpers for StyleLane."""

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Optional
import uuid


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def generate_id(prefix: str) -> str:
    """Generate a readable unique identifier with a short prefix."""
    return f"{prefix}-{uuid.uuid4().hex[:8].upper()}"


VALID_ROLES = ("admin", "store_manager")
VALID_SHIPMENT_STATUSES = ("pending", "shipped", "delivered")
VALID_CATEGORIES = (
    "Outerwear",
    "Dresses",
    "Tops",
    "Denim",
    "Footwear",
    "Accessories",
    "Activewear",
    "Formalwear",
)


@dataclass
class User:
    user_id: str
    username: str
    full_name: str
    email: str
    password_hash: str
    role: str = "store_manager"
    assigned_store_id: Optional[str] = None
    is_active: bool = True
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Store:
    store_id: str
    name: str
    code: str
    location: str
    manager_name: str = ""
    phone: str = ""
    email: str = ""
    status: str = "active"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Product:
    product_id: str
    name: str
    sku: str
    category: str
    price: float
    min_stock_level: int = 10
    description: str = ""
    image_url: str = ""
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class InventoryItem:
    inventory_id: str
    store_id: str
    product_id: str
    quantity: int = 0
    updated_at: str = field(default_factory=utc_now_iso)
    updated_by: str = "system"

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Shipment:
    shipment_id: str
    tracking_number: str
    product_id: str
    store_id: str
    supplier_name: str
    quantity: int
    status: str = "pending"
    expected_date: str = ""
    notes: str = ""
    created_by: str = "system"
    created_at: str = field(default_factory=utc_now_iso)
    updated_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class StockMovement:
    movement_id: str
    product_id: str
    store_id: str
    movement_type: str
    quantity_change: int
    previous_quantity: int
    new_quantity: int
    target_store_id: Optional[str] = None
    reason: str = ""
    performed_by: str = "system"
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Notification:
    notification_id: str
    title: str
    message: str
    severity: str = "info"
    category: str = "system"
    product_id: Optional[str] = None
    store_id: Optional[str] = None
    sns_sent: bool = False
    sns_message_id: str = ""
    is_read: bool = False
    created_at: str = field(default_factory=utc_now_iso)

    def to_dict(self) -> dict:
        return asdict(self)
