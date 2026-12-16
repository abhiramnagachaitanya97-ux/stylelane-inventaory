"""Amazon DynamoDB backend for StyleLane AWS deployment."""

from decimal import Decimal
from typing import Any, Optional

import boto3
from boto3.dynamodb.conditions import Attr
from botocore.exceptions import ClientError

from models.entities import utc_now_iso


def _to_dynamo(value: Any) -> Any:
    """Convert Python floats to Decimal for DynamoDB compatibility."""
    if isinstance(value, float):
        return Decimal(str(value))
    if isinstance(value, dict):
        return {k: _to_dynamo(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_to_dynamo(v) for v in value]
    return value


def _from_dynamo(value: Any) -> Any:
    """Convert DynamoDB Decimal objects back to int or float."""
    if isinstance(value, Decimal):
        return int(value) if value % 1 == 0 else float(value)
    if isinstance(value, dict):
        return {k: _from_dynamo(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_from_dynamo(v) for v in value]
    return value


class DynamoDBBackend:
    """Amazon DynamoDB implementation matching SQLiteBackend's repository interface."""

    TABLE_KEYS = {
        "users": "user_id",
        "stores": "store_id",
        "products": "product_id",
        "inventory": "inventory_id",
        "shipments": "shipment_id",
        "stock_movements": "movement_id",
        "notifications": "notification_id",
    }

    def __init__(
        self,
        region_name: str = "us-east-1",
        table_prefix: str = "stylelane_",
        aws_access_key_id: Optional[str] = None,
        aws_secret_access_key: Optional[str] = None,
        endpoint_url: Optional[str] = None,
    ):
        self.table_prefix = table_prefix
        session_kwargs: dict[str, Any] = {"region_name": region_name}
        if aws_access_key_id and aws_secret_access_key:
            session_kwargs["aws_access_key_id"] = aws_access_key_id
            session_kwargs["aws_secret_access_key"] = aws_secret_access_key
        if endpoint_url:
            session_kwargs["endpoint_url"] = endpoint_url

        self.dynamodb = boto3.resource("dynamodb", **session_kwargs)
        self.client = boto3.client("dynamodb", **session_kwargs)

    def _table_name(self, logical_name: str) -> str:
        return f"{self.table_prefix}{logical_name}"

    def _table(self, logical_name: str):
        return self.dynamodb.Table(self._table_name(logical_name))

    def _scan_all(self, logical_name: str, filter_expression=None) -> list[dict]:
        table = self._table(logical_name)
        kwargs = {}
        if filter_expression is not None:
            kwargs["FilterExpression"] = filter_expression
        items = []
        response = table.scan(**kwargs)
        items.extend(response.get("Items", []))
        while "LastEvaluatedKey" in response:
            kwargs["ExclusiveStartKey"] = response["LastEvaluatedKey"]
            response = table.scan(**kwargs)
            items.extend(response.get("Items", []))
        return [_from_dynamo(item) for item in items]

    def init_db(self) -> None:
        """Ensure all DynamoDB tables exist, creating missing ones on demand."""
        existing = set(self.client.list_tables().get("TableNames", []))
        for logical_name, pk in self.TABLE_KEYS.items():
            table_name = self._table_name(logical_name)
            if table_name in existing:
                continue
            try:
                table = self.dynamodb.create_table(
                    TableName=table_name,
                    KeySchema=[{"AttributeName": pk, "KeyType": "HASH"}],
                    AttributeDefinitions=[{"AttributeName": pk, "AttributeType": "S"}],
                    BillingMode="PAY_PER_REQUEST",
                )
                table.wait_until_exists()
            except ClientError as exc:
                if exc.response["Error"]["Code"] != "ResourceInUseException":
                    raise

    # ---------------- Users ----------------
    def create_user(self, user_dict: dict) -> dict:
        item = {
            **user_dict,
            "username": user_dict["username"].strip().lower(),
            "is_active": bool(user_dict.get("is_active", True)),
            "created_at": user_dict.get("created_at") or utc_now_iso(),
        }
        self._table("users").put_item(Item=_to_dynamo(item))
        return item

    def get_user_by_id(self, user_id: str) -> Optional[dict]:
        res = self._table("users").get_item(Key={"user_id": user_id})
        item = res.get("Item")
        return _from_dynamo(item) if item else None

    def get_user_by_username(self, username: str) -> Optional[dict]:
        target = username.strip().lower()
        items = self._scan_all("users", Attr("username").eq(target))
        return items[0] if items else None

    def list_users(self) -> list[dict]:
        items = self._scan_all("users")
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def update_user(self, user_id: str, updates: dict) -> Optional[dict]:
        existing = self.get_user_by_id(user_id)
        if not existing:
            return None
        allowed = {"full_name", "email", "role", "assigned_store_id", "is_active", "password_hash"}
        for key, val in updates.items():
            if key in allowed:
                existing[key] = bool(val) if key == "is_active" else val
        self._table("users").put_item(Item=_to_dynamo(existing))
        return existing

    def delete_user(self, user_id: str) -> bool:
        existing = self.get_user_by_id(user_id)
        if not existing:
            return False
        self._table("users").delete_item(Key={"user_id": user_id})
        return True

    # ---------------- Stores ----------------
    def create_store(self, store_dict: dict) -> dict:
        item = {
            **store_dict,
            "code": store_dict["code"].strip().upper(),
            "status": store_dict.get("status", "active"),
            "created_at": store_dict.get("created_at") or utc_now_iso(),
        }
        self._table("stores").put_item(Item=_to_dynamo(item))
        return item

    def get_store(self, store_id: str) -> Optional[dict]:
        res = self._table("stores").get_item(Key={"store_id": store_id})
        item = res.get("Item")
        return _from_dynamo(item) if item else None

    def get_store_by_code(self, code: str) -> Optional[dict]:
        target = code.strip().upper()
        items = self._scan_all("stores", Attr("code").eq(target))
        return items[0] if items else None

    def list_stores(self) -> list[dict]:
        items = self._scan_all("stores")
        return sorted(items, key=lambda x: x.get("created_at", ""))

    def update_store(self, store_id: str, updates: dict) -> Optional[dict]:
        existing = self.get_store(store_id)
        if not existing:
            return None
        allowed = {"name", "code", "location", "manager_name", "phone", "email", "status"}
        for key, val in updates.items():
            if key in allowed:
                existing[key] = val.strip().upper() if key == "code" else val
        self._table("stores").put_item(Item=_to_dynamo(existing))
        return existing

    def delete_store(self, store_id: str) -> bool:
        existing = self.get_store(store_id)
        if not existing:
            return False
        self._table("stores").delete_item(Key={"store_id": store_id})
        return True

    # ---------------- Products ----------------
    def create_product(self, product_dict: dict) -> dict:
        now = utc_now_iso()
        item = {
            **product_dict,
            "sku": product_dict["sku"].strip().upper(),
            "price": float(product_dict["price"]),
            "min_stock_level": int(product_dict.get("min_stock_level", 10)),
            "created_at": product_dict.get("created_at") or now,
            "updated_at": product_dict.get("updated_at") or now,
        }
        self._table("products").put_item(Item=_to_dynamo(item))
        return item

    def get_product(self, product_id: str) -> Optional[dict]:
        res = self._table("products").get_item(Key={"product_id": product_id})
        item = res.get("Item")
        return _from_dynamo(item) if item else None

    def get_product_by_sku(self, sku: str) -> Optional[dict]:
        target = sku.strip().upper()
        items = self._scan_all("products", Attr("sku").eq(target))
        return items[0] if items else None

    def list_products(self, search: str = "", category: str = "") -> list[dict]:
        items = self._scan_all("products")
        if search:
            q = search.strip().lower()
            items = [
                p for p in items
                if q in p.get("name", "").lower()
                or q in p.get("sku", "").lower()
                or q in p.get("product_id", "").lower()
            ]
        if category:
            cat = category.strip().lower()
            items = [p for p in items if p.get("category", "").lower() == cat]
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def update_product(self, product_id: str, updates: dict) -> Optional[dict]:
        existing = self.get_product(product_id)
        if not existing:
            return None
        allowed = {"name", "sku", "category", "price", "min_stock_level", "description", "image_url"}
        for key, val in updates.items():
            if key in allowed:
                if key == "sku":
                    existing[key] = val.strip().upper()
                elif key == "price":
                    existing[key] = float(val)
                elif key == "min_stock_level":
                    existing[key] = int(val)
                else:
                    existing[key] = val
        existing["updated_at"] = utc_now_iso()
        self._table("products").put_item(Item=_to_dynamo(existing))
        return existing

    def delete_product(self, product_id: str) -> bool:
        existing = self.get_product(product_id)
        if not existing:
            return False
        self._table("products").delete_item(Key={"product_id": product_id})
        for inv in self.list_inventory(product_id=product_id):
            self._table("inventory").delete_item(Key={"inventory_id": inv["inventory_id"]})
        return True

    # ---------------- Inventory ----------------
    def get_inventory_item(self, store_id: str, product_id: str) -> Optional[dict]:
        inventory_id = f"{store_id}#{product_id}"
        res = self._table("inventory").get_item(Key={"inventory_id": inventory_id})
        item = res.get("Item")
        return _from_dynamo(item) if item else None

    def upsert_inventory(
        self, store_id: str, product_id: str, quantity: int, updated_by: str = "system"
    ) -> dict:
        inventory_id = f"{store_id}#{product_id}"
        item = {
            "inventory_id": inventory_id,
            "store_id": store_id,
            "product_id": product_id,
            "quantity": int(quantity),
            "updated_at": utc_now_iso(),
            "updated_by": updated_by,
        }
        self._table("inventory").put_item(Item=_to_dynamo(item))
        return item

    def list_inventory(
        self, store_id: Optional[str] = None, product_id: Optional[str] = None
    ) -> list[dict]:
        items = self._scan_all("inventory")
        if store_id:
            items = [i for i in items if i.get("store_id") == store_id]
        if product_id:
            items = [i for i in items if i.get("product_id") == product_id]
        return sorted(items, key=lambda x: x.get("updated_at", ""), reverse=True)

    # ---------------- Shipments ----------------
    def create_shipment(self, shipment_dict: dict) -> dict:
        now = utc_now_iso()
        item = {
            **shipment_dict,
            "tracking_number": shipment_dict["tracking_number"].strip().upper(),
            "quantity": int(shipment_dict["quantity"]),
            "status": shipment_dict.get("status", "pending"),
            "created_at": shipment_dict.get("created_at") or now,
            "updated_at": shipment_dict.get("updated_at") or now,
        }
        self._table("shipments").put_item(Item=_to_dynamo(item))
        return item

    def get_shipment(self, shipment_id: str) -> Optional[dict]:
        res = self._table("shipments").get_item(Key={"shipment_id": shipment_id})
        item = res.get("Item")
        return _from_dynamo(item) if item else None

    def list_shipments(self, status: str = "") -> list[dict]:
        items = self._scan_all("shipments")
        if status:
            st = status.strip().lower()
            items = [s for s in items if s.get("status", "").lower() == st]
        return sorted(items, key=lambda x: x.get("created_at", ""), reverse=True)

    def update_shipment(self, shipment_id: str, updates: dict) -> Optional[dict]:
        existing = self.get_shipment(shipment_id)
        if not existing:
            return None
        allowed = {"status", "expected_date", "notes", "supplier_name"}
        for key, val in updates.items():
            if key in allowed:
                existing[key] = val
        existing["updated_at"] = utc_now_iso()
        self._table("shipments").put_item(Item=_to_dynamo(existing))
        return existing

    # ---------------- Stock Movements ----------------
    def create_stock_movement(self, movement_dict: dict) -> dict:
        item = {
            **movement_dict,
            "quantity_change": int(movement_dict["quantity_change"]),
            "previous_quantity": int(movement_dict["previous_quantity"]),
            "new_quantity": int(movement_dict["new_quantity"]),
            "created_at": movement_dict.get("created_at") or utc_now_iso(),
        }
        self._table("stock_movements").put_item(Item=_to_dynamo(item))
        return item

    def list_stock_movements(
        self,
        limit: int = 100,
        store_id: Optional[str] = None,
        product_id: Optional[str] = None,
    ) -> list[dict]:
        items = self._scan_all("stock_movements")
        if store_id:
            items = [
                m for m in items
                if m.get("store_id") == store_id or m.get("target_store_id") == store_id
            ]
        if product_id:
            items = [m for m in items if m.get("product_id") == product_id]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items[: int(limit)]

    # ---------------- Notifications ----------------
    def create_notification(self, notification_dict: dict) -> dict:
        item = {
            **notification_dict,
            "sns_sent": bool(notification_dict.get("sns_sent", False)),
            "is_read": bool(notification_dict.get("is_read", False)),
            "created_at": notification_dict.get("created_at") or utc_now_iso(),
        }
        self._table("notifications").put_item(Item=_to_dynamo(item))
        return item

    def list_notifications(
        self, unread_only: bool = False, limit: int = 100
    ) -> list[dict]:
        items = self._scan_all("notifications")
        if unread_only:
            items = [n for n in items if not n.get("is_read", False)]
        items.sort(key=lambda x: x.get("created_at", ""), reverse=True)
        return items[: int(limit)]

    def mark_notification_read(self, notification_id: str) -> Optional[dict]:
        res = self._table("notifications").get_item(
            Key={"notification_id": notification_id}
        )
        item = res.get("Item")
        if not item:
            return None
        data = _from_dynamo(item)
        data["is_read"] = True
        self._table("notifications").put_item(Item=_to_dynamo(data))
        return data

    def mark_all_notifications_read(self) -> int:
        unread = self.list_notifications(unread_only=True, limit=500)
        count = 0
        for item in unread:
            item["is_read"] = True
            self._table("notifications").put_item(Item=_to_dynamo(item))
            count += 1
        return count
