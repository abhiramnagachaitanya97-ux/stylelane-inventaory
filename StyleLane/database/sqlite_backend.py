"""SQLite database backend for local StyleLane development and testing."""

import sqlite3
from contextlib import contextmanager
from typing import Optional

from models.entities import utc_now_iso


class SQLiteBackend:
    """SQLite implementation of the StyleLane data store."""

    def __init__(self, db_path: str):
        self.db_path = db_path

    @contextmanager
    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _row_to_dict(row: Optional[sqlite3.Row]) -> Optional[dict]:
        if row is None:
            return None
        return dict(row)

    def init_db(self) -> None:
        """Create all tables if they do not exist."""
        with self._get_conn() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS users (
                    user_id TEXT PRIMARY KEY,
                    username TEXT UNIQUE NOT NULL,
                    full_name TEXT NOT NULL,
                    email TEXT NOT NULL,
                    password_hash TEXT NOT NULL,
                    role TEXT NOT NULL DEFAULT 'store_manager',
                    assigned_store_id TEXT,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS stores (
                    store_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    code TEXT UNIQUE NOT NULL,
                    location TEXT NOT NULL,
                    manager_name TEXT DEFAULT '',
                    phone TEXT DEFAULT '',
                    email TEXT DEFAULT '',
                    status TEXT NOT NULL DEFAULT 'active',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS products (
                    product_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    sku TEXT UNIQUE NOT NULL,
                    category TEXT NOT NULL,
                    price REAL NOT NULL,
                    min_stock_level INTEGER NOT NULL DEFAULT 10,
                    description TEXT DEFAULT '',
                    image_url TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS inventory (
                    inventory_id TEXT PRIMARY KEY,
                    store_id TEXT NOT NULL,
                    product_id TEXT NOT NULL,
                    quantity INTEGER NOT NULL DEFAULT 0,
                    updated_at TEXT NOT NULL,
                    updated_by TEXT NOT NULL DEFAULT 'system',
                    UNIQUE(store_id, product_id),
                    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE,
                    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS shipments (
                    shipment_id TEXT PRIMARY KEY,
                    tracking_number TEXT UNIQUE NOT NULL,
                    product_id TEXT NOT NULL,
                    store_id TEXT NOT NULL,
                    supplier_name TEXT NOT NULL,
                    quantity INTEGER NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    expected_date TEXT DEFAULT '',
                    notes TEXT DEFAULT '',
                    created_by TEXT NOT NULL DEFAULT 'system',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    FOREIGN KEY (product_id) REFERENCES products(product_id) ON DELETE CASCADE,
                    FOREIGN KEY (store_id) REFERENCES stores(store_id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS stock_movements (
                    movement_id TEXT PRIMARY KEY,
                    product_id TEXT NOT NULL,
                    store_id TEXT NOT NULL,
                    target_store_id TEXT,
                    movement_type TEXT NOT NULL,
                    quantity_change INTEGER NOT NULL,
                    previous_quantity INTEGER NOT NULL,
                    new_quantity INTEGER NOT NULL,
                    reason TEXT DEFAULT '',
                    performed_by TEXT NOT NULL DEFAULT 'system',
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    notification_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    message TEXT NOT NULL,
                    severity TEXT NOT NULL DEFAULT 'info',
                    category TEXT NOT NULL DEFAULT 'system',
                    product_id TEXT,
                    store_id TEXT,
                    sns_sent INTEGER NOT NULL DEFAULT 0,
                    sns_message_id TEXT DEFAULT '',
                    is_read INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

    # ---------------- Users ----------------
    @staticmethod
    def _normalize_user(data: Optional[dict]) -> Optional[dict]:
        if not data:
            return None
        data["is_active"] = bool(data.get("is_active", 1))
        return data

    def create_user(self, user_dict: dict) -> dict:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO users (
                    user_id, username, full_name, email, password_hash,
                    role, assigned_store_id, is_active, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    user_dict["user_id"],
                    user_dict["username"].strip().lower(),
                    user_dict["full_name"].strip(),
                    user_dict["email"].strip(),
                    user_dict["password_hash"],
                    user_dict["role"],
                    user_dict.get("assigned_store_id") or None,
                    1 if user_dict.get("is_active", True) else 0,
                    user_dict.get("created_at") or utc_now_iso(),
                ),
            )
        return self.get_user_by_id(user_dict["user_id"])

    def get_user_by_id(self, user_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE user_id = ?", (user_id,)
            ).fetchone()
            return self._normalize_user(self._row_to_dict(row))

    def get_user_by_username(self, username: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(username) = LOWER(?)",
                (username.strip(),),
            ).fetchone()
            return self._normalize_user(self._row_to_dict(row))

    def list_users(self) -> list[dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM users ORDER BY created_at DESC"
            ).fetchall()
            return [self._normalize_user(dict(r)) for r in rows]

    def update_user(self, user_id: str, updates: dict) -> Optional[dict]:
        allowed = {"full_name", "email", "role", "assigned_store_id", "is_active", "password_hash"}
        fields = []
        values = []
        for key, val in updates.items():
            if key in allowed:
                fields.append(f"{key} = ?")
                if key == "is_active":
                    values.append(1 if val else 0)
                else:
                    values.append(val)
        if not fields:
            return self.get_user_by_id(user_id)
        values.append(user_id)
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE users SET {', '.join(fields)} WHERE user_id = ?",
                values,
            )
        return self.get_user_by_id(user_id)

    def delete_user(self, user_id: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM users WHERE user_id = ?", (user_id,))
            return cur.rowcount > 0

    # ---------------- Stores ----------------
    def create_store(self, store_dict: dict) -> dict:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO stores (
                    store_id, name, code, location, manager_name,
                    phone, email, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    store_dict["store_id"],
                    store_dict["name"].strip(),
                    store_dict["code"].strip().upper(),
                    store_dict["location"].strip(),
                    store_dict.get("manager_name", "").strip(),
                    store_dict.get("phone", "").strip(),
                    store_dict.get("email", "").strip(),
                    store_dict.get("status", "active"),
                    store_dict.get("created_at") or utc_now_iso(),
                ),
            )
        return self.get_store(store_dict["store_id"])

    def get_store(self, store_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM stores WHERE store_id = ?", (store_id,)
            ).fetchone()
            return self._row_to_dict(row)

    def get_store_by_code(self, code: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM stores WHERE UPPER(code) = UPPER(?)", (code.strip(),)
            ).fetchone()
            return self._row_to_dict(row)

    def list_stores(self) -> list[dict]:
        with self._get_conn() as conn:
            rows = conn.execute(
                "SELECT * FROM stores ORDER BY created_at ASC"
            ).fetchall()
            return [dict(r) for r in rows]

    def update_store(self, store_id: str, updates: dict) -> Optional[dict]:
        allowed = {"name", "code", "location", "manager_name", "phone", "email", "status"}
        fields = []
        values = []
        for key, val in updates.items():
            if key in allowed:
                fields.append(f"{key} = ?")
                values.append(val.strip().upper() if key == "code" else val)
        if not fields:
            return self.get_store(store_id)
        values.append(store_id)
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE stores SET {', '.join(fields)} WHERE store_id = ?",
                values,
            )
        return self.get_store(store_id)

    def delete_store(self, store_id: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM stores WHERE store_id = ?", (store_id,))
            return cur.rowcount > 0

    # ---------------- Products ----------------
    def create_product(self, product_dict: dict) -> dict:
        now = utc_now_iso()
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO products (
                    product_id, name, sku, category, price, min_stock_level,
                    description, image_url, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_dict["product_id"],
                    product_dict["name"].strip(),
                    product_dict["sku"].strip().upper(),
                    product_dict["category"].strip(),
                    float(product_dict["price"]),
                    int(product_dict.get("min_stock_level", 10)),
                    product_dict.get("description", "").strip(),
                    product_dict.get("image_url", ""),
                    product_dict.get("created_at") or now,
                    product_dict.get("updated_at") or now,
                ),
            )
        return self.get_product(product_dict["product_id"])

    def get_product(self, product_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE product_id = ?", (product_id,)
            ).fetchone()
            return self._row_to_dict(row)

    def get_product_by_sku(self, sku: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM products WHERE UPPER(sku) = UPPER(?)", (sku.strip(),)
            ).fetchone()
            return self._row_to_dict(row)

    def list_products(self, search: str = "", category: str = "") -> list[dict]:
        query = "SELECT * FROM products WHERE 1=1"
        params = []
        if search:
            like = f"%{search.strip()}%"
            query += " AND (LOWER(name) LIKE LOWER(?) OR LOWER(sku) LIKE LOWER(?) OR LOWER(product_id) LIKE LOWER(?))"
            params.extend([like, like, like])
        if category:
            query += " AND LOWER(category) = LOWER(?)"
            params.append(category.strip())
        query += " ORDER BY created_at DESC"
        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def update_product(self, product_id: str, updates: dict) -> Optional[dict]:
        allowed = {"name", "sku", "category", "price", "min_stock_level", "description", "image_url"}
        fields = []
        values = []
        for key, val in updates.items():
            if key in allowed:
                fields.append(f"{key} = ?")
                if key == "sku":
                    values.append(val.strip().upper())
                elif key == "price":
                    values.append(float(val))
                elif key == "min_stock_level":
                    values.append(int(val))
                else:
                    values.append(val)
        fields.append("updated_at = ?")
        values.append(utc_now_iso())
        values.append(product_id)
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE products SET {', '.join(fields)} WHERE product_id = ?",
                values,
            )
        return self.get_product(product_id)

    def delete_product(self, product_id: str) -> bool:
        with self._get_conn() as conn:
            cur = conn.execute("DELETE FROM products WHERE product_id = ?", (product_id,))
            return cur.rowcount > 0

    # ---------------- Inventory ----------------
    def get_inventory_item(self, store_id: str, product_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM inventory WHERE store_id = ? AND product_id = ?",
                (store_id, product_id),
            ).fetchone()
            return self._row_to_dict(row)

    def upsert_inventory(
        self, store_id: str, product_id: str, quantity: int, updated_by: str = "system"
    ) -> dict:
        inventory_id = f"{store_id}#{product_id}"
        now = utc_now_iso()
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO inventory (inventory_id, store_id, product_id, quantity, updated_at, updated_by)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(store_id, product_id) DO UPDATE SET
                    quantity = excluded.quantity,
                    updated_at = excluded.updated_at,
                    updated_by = excluded.updated_by
                """,
                (inventory_id, store_id, product_id, int(quantity), now, updated_by),
            )
        return self.get_inventory_item(store_id, product_id)

    def list_inventory(
        self, store_id: Optional[str] = None, product_id: Optional[str] = None
    ) -> list[dict]:
        query = "SELECT * FROM inventory WHERE 1=1"
        params = []
        if store_id:
            query += " AND store_id = ?"
            params.append(store_id)
        if product_id:
            query += " AND product_id = ?"
            params.append(product_id)
        query += " ORDER BY updated_at DESC"
        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    # ---------------- Shipments ----------------
    def create_shipment(self, shipment_dict: dict) -> dict:
        now = utc_now_iso()
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO shipments (
                    shipment_id, tracking_number, product_id, store_id, supplier_name,
                    quantity, status, expected_date, notes, created_by, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    shipment_dict["shipment_id"],
                    shipment_dict["tracking_number"].strip().upper(),
                    shipment_dict["product_id"],
                    shipment_dict["store_id"],
                    shipment_dict["supplier_name"].strip(),
                    int(shipment_dict["quantity"]),
                    shipment_dict.get("status", "pending"),
                    shipment_dict.get("expected_date", ""),
                    shipment_dict.get("notes", ""),
                    shipment_dict.get("created_by", "system"),
                    shipment_dict.get("created_at") or now,
                    shipment_dict.get("updated_at") or now,
                ),
            )
        return self.get_shipment(shipment_dict["shipment_id"])

    def get_shipment(self, shipment_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM shipments WHERE shipment_id = ?", (shipment_id,)
            ).fetchone()
            return self._row_to_dict(row)

    def list_shipments(self, status: str = "") -> list[dict]:
        query = "SELECT * FROM shipments WHERE 1=1"
        params = []
        if status:
            query += " AND LOWER(status) = LOWER(?)"
            params.append(status.strip())
        query += " ORDER BY created_at DESC"
        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    def update_shipment(self, shipment_id: str, updates: dict) -> Optional[dict]:
        allowed = {"status", "expected_date", "notes", "supplier_name"}
        fields = []
        values = []
        for key, val in updates.items():
            if key in allowed:
                fields.append(f"{key} = ?")
                values.append(val)
        fields.append("updated_at = ?")
        values.append(utc_now_iso())
        values.append(shipment_id)
        with self._get_conn() as conn:
            conn.execute(
                f"UPDATE shipments SET {', '.join(fields)} WHERE shipment_id = ?",
                values,
            )
        return self.get_shipment(shipment_id)

    # ---------------- Stock Movements ----------------
    def create_stock_movement(self, movement_dict: dict) -> dict:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO stock_movements (
                    movement_id, product_id, store_id, target_store_id, movement_type,
                    quantity_change, previous_quantity, new_quantity, reason,
                    performed_by, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    movement_dict["movement_id"],
                    movement_dict["product_id"],
                    movement_dict["store_id"],
                    movement_dict.get("target_store_id"),
                    movement_dict["movement_type"],
                    int(movement_dict["quantity_change"]),
                    int(movement_dict["previous_quantity"]),
                    int(movement_dict["new_quantity"]),
                    movement_dict.get("reason", ""),
                    movement_dict.get("performed_by", "system"),
                    movement_dict.get("created_at") or utc_now_iso(),
                ),
            )
        return movement_dict

    def list_stock_movements(
        self,
        limit: int = 100,
        store_id: Optional[str] = None,
        product_id: Optional[str] = None,
    ) -> list[dict]:
        query = "SELECT * FROM stock_movements WHERE 1=1"
        params = []
        if store_id:
            query += " AND (store_id = ? OR target_store_id = ?)"
            params.extend([store_id, store_id])
        if product_id:
            query += " AND product_id = ?"
            params.append(product_id)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(int(limit))
        with self._get_conn() as conn:
            rows = conn.execute(query, params).fetchall()
            return [dict(r) for r in rows]

    # ---------------- Notifications ----------------
    @staticmethod
    def _normalize_notification(data: Optional[dict]) -> Optional[dict]:
        if not data:
            return None
        data["sns_sent"] = bool(data.get("sns_sent", 0))
        data["is_read"] = bool(data.get("is_read", 0))
        return data

    def create_notification(self, notification_dict: dict) -> dict:
        with self._get_conn() as conn:
            conn.execute(
                """
                INSERT INTO notifications (
                    notification_id, title, message, severity, category,
                    product_id, store_id, sns_sent, sns_message_id, is_read, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notification_dict["notification_id"],
                    notification_dict["title"],
                    notification_dict["message"],
                    notification_dict.get("severity", "info"),
                    notification_dict.get("category", "system"),
                    notification_dict.get("product_id"),
                    notification_dict.get("store_id"),
                    1 if notification_dict.get("sns_sent", False) else 0,
                    notification_dict.get("sns_message_id", ""),
                    1 if notification_dict.get("is_read", False) else 0,
                    notification_dict.get("created_at") or utc_now_iso(),
                ),
            )
        with self._get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM notifications WHERE notification_id = ?",
                (notification_dict["notification_id"],),
            ).fetchone()
            return self._normalize_notification(self._row_to_dict(row))

    def list_notifications(
        self, unread_only: bool = False, limit: int = 100
    ) -> list[dict]:
        query = "SELECT * FROM notifications"
        if unread_only:
            query += " WHERE is_read = 0"
        query += " ORDER BY created_at DESC LIMIT ?"
        with self._get_conn() as conn:
            rows = conn.execute(query, (int(limit),)).fetchall()
            return [self._normalize_notification(dict(r)) for r in rows]

    def mark_notification_read(self, notification_id: str) -> Optional[dict]:
        with self._get_conn() as conn:
            conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE notification_id = ?",
                (notification_id,),
            )
            row = conn.execute(
                "SELECT * FROM notifications WHERE notification_id = ?",
                (notification_id,),
            ).fetchone()
            return self._normalize_notification(self._row_to_dict(row))

    def mark_all_notifications_read(self) -> int:
        with self._get_conn() as conn:
            cur = conn.execute("UPDATE notifications SET is_read = 1 WHERE is_read = 0")
            return cur.rowcount
