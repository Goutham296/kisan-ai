from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.repositories.base import (
    DEFAULT_PILOT_INVENTORY,
    DEFAULT_PILOT_PROFILE,
    LEGACY_SEED_ORDER_IDS,
    LEGACY_SEED_SKUS,
    DuplicateOrderError,
    DuplicateRestockError,
    InsufficientStockError,
    InvalidStatusTransitionError,
    NotFoundError,
    OrderCancellationError,
    ProductConflictError,
    ShopRepository,
    VALID_NEXT_ORDER_STATUS,
    compute_packing_for_line,
)
from app.schemas import (
    BusinessProfile,
    InventoryItem,
    MetricsSummary,
    OrderCreateRequest,
    OrderLineInput,
    OrderRecord,
    OrderStatus,
    ProductCreateRequest,
    ProductUpdateRequest,
)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteShopRepository(ShopRepository):
    """Local development SQLite adapter with safe migration, packing math, and idempotency."""

    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def _ensure_column(
        self, conn: sqlite3.Connection, table: str, column: str, definition: str
    ) -> None:
        existing = {
            row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()
        }
        if column not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS business_profile (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    shop_name TEXT NOT NULL,
                    shop_name_te TEXT NOT NULL DEFAULT '',
                    business_type TEXT NOT NULL,
                    location TEXT NOT NULL DEFAULT '',
                    owner_language TEXT NOT NULL DEFAULT 'te-IN',
                    currency TEXT NOT NULL DEFAULT 'INR',
                    is_demo_profile INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS inventory (
                    sku TEXT PRIMARY KEY,
                    name_en TEXT NOT NULL,
                    name_te TEXT NOT NULL,
                    aliases_json TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'General',
                    unit TEXT NOT NULL,
                    supported_pack_sizes_json TEXT NOT NULL DEFAULT '[]',
                    supports_bulk INTEGER NOT NULL DEFAULT 0,
                    stock_qty REAL NOT NULL,
                    low_stock_threshold REAL NOT NULL,
                    unit_price_inr REAL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    is_demo_data INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS orders (
                    id TEXT PRIMARY KEY,
                    customer_name TEXT NOT NULL,
                    order_type TEXT NOT NULL DEFAULT 'retail',
                    items_json TEXT NOT NULL,
                    total_inr REAL,
                    status TEXT NOT NULL,
                    notes TEXT,
                    transcript_te TEXT,
                    source TEXT NOT NULL,
                    client_request_id TEXT,
                    is_demo_data INTEGER NOT NULL DEFAULT 0,
                    was_edited INTEGER NOT NULL DEFAULT 0,
                    edited_fields_json TEXT NOT NULL DEFAULT '[]',
                    parse_latency_ms INTEGER,
                    time_to_confirm_ms INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS restock_idempotency (
                    client_request_id TEXT PRIMARY KEY,
                    sku TEXT NOT NULL,
                    delta_qty REAL NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            # Safe forward-migration for existing v0.1 SQLite files
            self._ensure_column(conn, "inventory", "category", "TEXT NOT NULL DEFAULT 'General'")
            self._ensure_column(
                conn, "inventory", "supported_pack_sizes_json", "TEXT NOT NULL DEFAULT '[]'"
            )
            self._ensure_column(conn, "inventory", "supports_bulk", "INTEGER NOT NULL DEFAULT 0")
            self._ensure_column(conn, "inventory", "is_active", "INTEGER NOT NULL DEFAULT 1")
            self._ensure_column(conn, "inventory", "is_demo_data", "INTEGER NOT NULL DEFAULT 0")

            self._ensure_column(conn, "orders", "order_type", "TEXT NOT NULL DEFAULT 'retail'")
            self._ensure_column(conn, "orders", "client_request_id", "TEXT")
            self._ensure_column(conn, "orders", "is_demo_data", "INTEGER NOT NULL DEFAULT 0")
            self._ensure_column(conn, "orders", "cancelled_at", "TEXT")
            self._ensure_column(conn, "orders", "cancellation_reason", "TEXT")
            self._migrate_nullable_prices(conn)
            conn.execute(
                """
                CREATE UNIQUE INDEX IF NOT EXISTS idx_orders_client_request_id
                ON orders(client_request_id)
                WHERE client_request_id IS NOT NULL
                """
            )

    def _migrate_nullable_prices(self, conn: sqlite3.Connection) -> None:
        """Relax legacy NOT NULL constraints on unit_price_inr / total_inr without losing rows."""
        inv_cols = {r["name"]: r["notnull"] for r in conn.execute("PRAGMA table_info(inventory)").fetchall()}
        if inv_cols.get("unit_price_inr") == 1:
            conn.executescript(
                """
                CREATE TABLE inventory_new (
                    sku TEXT PRIMARY KEY,
                    name_en TEXT NOT NULL,
                    name_te TEXT NOT NULL,
                    aliases_json TEXT NOT NULL,
                    category TEXT NOT NULL DEFAULT 'General',
                    unit TEXT NOT NULL,
                    supported_pack_sizes_json TEXT NOT NULL DEFAULT '[]',
                    supports_bulk INTEGER NOT NULL DEFAULT 0,
                    stock_qty REAL NOT NULL,
                    low_stock_threshold REAL NOT NULL,
                    unit_price_inr REAL,
                    is_active INTEGER NOT NULL DEFAULT 1,
                    is_demo_data INTEGER NOT NULL DEFAULT 0
                );
                INSERT INTO inventory_new (
                    sku, name_en, name_te, aliases_json, category, unit,
                    supported_pack_sizes_json, supports_bulk,
                    stock_qty, low_stock_threshold, unit_price_inr,
                    is_active, is_demo_data
                )
                SELECT
                    sku, name_en, name_te, aliases_json, category, unit,
                    supported_pack_sizes_json, supports_bulk,
                    stock_qty, low_stock_threshold, unit_price_inr,
                    is_active, is_demo_data
                FROM inventory;
                DROP TABLE inventory;
                ALTER TABLE inventory_new RENAME TO inventory;
                """
            )

        ord_cols = {r["name"]: r["notnull"] for r in conn.execute("PRAGMA table_info(orders)").fetchall()}
        if ord_cols.get("total_inr") == 1:
            conn.executescript(
                """
                CREATE TABLE orders_new (
                    id TEXT PRIMARY KEY,
                    customer_name TEXT NOT NULL,
                    order_type TEXT NOT NULL DEFAULT 'retail',
                    items_json TEXT NOT NULL,
                    total_inr REAL,
                    status TEXT NOT NULL,
                    notes TEXT,
                    transcript_te TEXT,
                    source TEXT NOT NULL,
                    client_request_id TEXT,
                    is_demo_data INTEGER NOT NULL DEFAULT 0,
                    was_edited INTEGER NOT NULL DEFAULT 0,
                    edited_fields_json TEXT NOT NULL DEFAULT '[]',
                    parse_latency_ms INTEGER,
                    time_to_confirm_ms INTEGER,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                INSERT INTO orders_new (
                    id, customer_name, order_type, items_json, total_inr, status, notes,
                    transcript_te, source, client_request_id, is_demo_data,
                    was_edited, edited_fields_json, parse_latency_ms, time_to_confirm_ms,
                    created_at, updated_at
                )
                SELECT
                    id, customer_name, order_type, items_json, total_inr, status, notes,
                    transcript_te, source, client_request_id, is_demo_data,
                    was_edited, edited_fields_json, parse_latency_ms, time_to_confirm_ms,
                    created_at, updated_at
                FROM orders;
                DROP TABLE orders;
                ALTER TABLE orders_new RENAME TO orders;
                """
            )

    def _insert_inventory_item(self, conn: sqlite3.Connection, item: InventoryItem) -> None:
        conn.execute(
            """
            INSERT OR IGNORE INTO inventory (
                sku, name_en, name_te, aliases_json, category, unit,
                supported_pack_sizes_json, supports_bulk,
                stock_qty, low_stock_threshold, unit_price_inr,
                is_active, is_demo_data
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item.sku,
                item.name_en,
                item.name_te,
                json.dumps(item.aliases, ensure_ascii=False),
                item.category,
                item.unit,
                json.dumps(item.supported_pack_sizes_g),
                1 if item.supports_bulk else 0,
                item.stock_qty,
                item.low_stock_threshold,
                item.unit_price_inr,
                1 if item.is_active else 0,
                1 if item.is_demo_data else 0,
            ),
        )

    def seed_if_empty(self, seed_demo_orders: bool = False) -> None:
        with self._connect() as conn:
            # 1. Seed default business profile if missing
            prof = conn.execute("SELECT id FROM business_profile WHERE id = 1").fetchone()
            if not prof:
                conn.execute(
                    """
                    INSERT INTO business_profile (
                        id, shop_name, shop_name_te, business_type,
                        location, owner_language, currency, is_demo_profile
                    ) VALUES (1, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        DEFAULT_PILOT_PROFILE.shop_name,
                        DEFAULT_PILOT_PROFILE.shop_name_te,
                        DEFAULT_PILOT_PROFILE.business_type,
                        DEFAULT_PILOT_PROFILE.location,
                        DEFAULT_PILOT_PROFILE.owner_language,
                        DEFAULT_PILOT_PROFILE.currency,
                        1 if DEFAULT_PILOT_PROFILE.is_demo_profile else 0,
                    ),
                )

            # 2. Safely migrate legacy v0.1 synthetic seed records ONLY (never touch genuine user records)
            existing_skus = {
                row["sku"] for row in conn.execute("SELECT sku FROM inventory").fetchall()
            }
            if existing_skus & LEGACY_SEED_SKUS:
                # Find any SKUs referenced by genuine user-created orders (non-legacy IDs)
                protected_skus: set[str] = set()
                user_orders = conn.execute("SELECT id, items_json FROM orders").fetchall()
                for ord_row in user_orders:
                    if ord_row["id"] in LEGACY_SEED_ORDER_IDS:
                        continue
                    for line in json.loads(ord_row["items_json"]):
                        protected_skus.add(line.get("sku", ""))

                # Remove only the two legacy synthetic sample orders
                for legacy_id in LEGACY_SEED_ORDER_IDS:
                    conn.execute("DELETE FROM orders WHERE id = ?", (legacy_id,))

                # Remove unreferenced legacy seed SKUs; deactivate any that a user order referenced
                for legacy_sku in LEGACY_SEED_SKUS:
                    if legacy_sku in protected_skus:
                        conn.execute(
                            "UPDATE inventory SET is_active = 0 WHERE sku = ?", (legacy_sku,)
                        )
                    else:
                        conn.execute("DELETE FROM inventory WHERE sku = ?", (legacy_sku,))

            # 3. Seed pilot tea powder catalog if no active products exist
            active_count = conn.execute(
                "SELECT COUNT(*) AS cnt FROM inventory WHERE is_active = 1"
            ).fetchone()["cnt"]
            if active_count == 0:
                for item in DEFAULT_PILOT_INVENTORY:
                    self._insert_inventory_item(conn, item)
            else:
                # Keep demo REGULAR_TEA aligned with natural Telugu label (సాధారణ టీ పొడి)
                conn.execute(
                    "UPDATE inventory SET name_te = 'సాధారణ టీ పొడి' WHERE sku = 'REGULAR_TEA' AND is_demo_data = 1 AND name_te = 'రెగ్యులర్ టీ పొడి'"
                )

            # 4. Seed clearly labeled synthetic demonstration orders ONLY in demo repositories (M5)
            order_count = conn.execute("SELECT COUNT(*) AS cnt FROM orders").fetchone()["cnt"]
            if seed_demo_orders and order_count == 0:
                now = _utc_now_iso()
                demo_orders = [
                    (
                        "DEMO-ORD-01",
                        "Demo Retail Customer A (Sample)",
                        "retail",
                        json.dumps(
                            [
                                {
                                    "sku": "LAMSA_MIX_TEA",
                                    "item_name": "Lamsa Mix Tea Powder",
                                    "quantity": 2.0,
                                    "unit": "kg",
                                    "pack_size_g": 500,
                                    "is_bulk": False,
                                    "packet_count": 4,
                                    "packing_summary": "4 × 500 g packs",
                                }
                            ],
                            ensure_ascii=False,
                        ),
                        None,
                        "packing",
                        "Synthetic demo retail order",
                        "లమ్సా మిక్స్ టీ పొడి 2 కేజీ 500 గ్రాముల ప్యాకెట్లు",
                        "voice",
                        "seed-demo-ord-01",
                        1,
                        0,
                        "[]",
                        None,
                        None,
                        now,
                        now,
                    ),
                    (
                        "DEMO-ORD-02",
                        "Demo Wholesale Buyer B (Sample)",
                        "wholesale",
                        json.dumps(
                            [
                                {
                                    "sku": "REGULAR_TEA",
                                    "item_name": "Regular Tea Powder",
                                    "quantity": 10.0,
                                    "unit": "kg",
                                    "pack_size_g": None,
                                    "is_bulk": True,
                                    "packet_count": None,
                                    "packing_summary": "Bulk 10 kg",
                                },
                                {
                                    "sku": "GREEN_TEA_PACKETS",
                                    "item_name": "Green Tea Packets",
                                    "quantity": 5.0,
                                    "unit": "packet",
                                    "pack_size_g": None,
                                    "is_bulk": False,
                                    "packet_count": 5,
                                    "packing_summary": "5 packets",
                                },
                            ],
                            ensure_ascii=False,
                        ),
                        None,
                        "ready",
                        "Synthetic demo wholesale bulk order",
                        "రెగ్యులర్ టీ పొడి 10 కేజీ బల్క్, 5 గ్రీన్ టీ ప్యాకెట్లు",
                        "voice",
                        "seed-demo-ord-02",
                        1,
                        0,
                        "[]",
                        None,
                        None,
                        now,
                        now,
                    ),
                ]
                conn.executemany(
                    """
                    INSERT OR IGNORE INTO orders (
                        id, customer_name, order_type, items_json, total_inr, status, notes,
                        transcript_te, source, client_request_id, is_demo_data,
                        was_edited, edited_fields_json, parse_latency_ms, time_to_confirm_ms,
                        created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    demo_orders,
                )

    @staticmethod
    def _row_to_profile(row: sqlite3.Row) -> BusinessProfile:
        return BusinessProfile(
            shop_name=row["shop_name"],
            shop_name_te=row["shop_name_te"],
            business_type=row["business_type"],
            location=row["location"],
            owner_language=row["owner_language"],
            currency=row["currency"],
            is_demo_profile=bool(row["is_demo_profile"]),
        )

    @staticmethod
    def _row_to_item(row: sqlite3.Row) -> InventoryItem:
        return InventoryItem(
            sku=row["sku"],
            name_en=row["name_en"],
            name_te=row["name_te"],
            aliases=json.loads(row["aliases_json"]),
            category=row["category"],
            unit=row["unit"],
            supported_pack_sizes_g=json.loads(row["supported_pack_sizes_json"]),
            supports_bulk=bool(row["supports_bulk"]),
            stock_qty=float(row["stock_qty"]),
            low_stock_threshold=float(row["low_stock_threshold"]),
            unit_price_inr=float(row["unit_price_inr"]) if row["unit_price_inr"] is not None else None,
            is_active=bool(row["is_active"]),
            is_demo_data=bool(row["is_demo_data"]),
        )

    @staticmethod
    def _row_to_order(row: sqlite3.Row) -> OrderRecord:
        raw_items = json.loads(row["items_json"])
        return OrderRecord(
            id=row["id"],
            customer_name=row["customer_name"],
            order_type=row["order_type"] or "retail",
            items=[OrderLineInput(**i) for i in raw_items],
            total_inr=float(row["total_inr"]) if row["total_inr"] is not None else None,
            status=row["status"],
            notes=row["notes"],
            transcript_te=row["transcript_te"],
            source=row["source"],
            client_request_id=row["client_request_id"],
            is_demo_data=bool(row["is_demo_data"]),
            was_edited=bool(row["was_edited"]),
            edited_fields=json.loads(row["edited_fields_json"]),
            parse_latency_ms=row["parse_latency_ms"],
            time_to_confirm_ms=row["time_to_confirm_ms"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            cancelled_at=row["cancelled_at"] if "cancelled_at" in row.keys() else None,
            cancellation_reason=row["cancellation_reason"] if "cancellation_reason" in row.keys() else None,
        )

    def get_business_profile(self) -> BusinessProfile:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM business_profile WHERE id = 1").fetchone()
            return self._row_to_profile(row) if row else DEFAULT_PILOT_PROFILE

    def update_business_profile(self, profile: BusinessProfile) -> BusinessProfile:
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE business_profile
                SET shop_name = ?, shop_name_te = ?, business_type = ?,
                    location = ?, owner_language = ?, currency = ?, is_demo_profile = ?
                WHERE id = 1
                """,
                (
                    profile.shop_name.strip(),
                    profile.shop_name_te.strip(),
                    profile.business_type.strip(),
                    profile.location.strip(),
                    profile.owner_language.strip(),
                    profile.currency.strip(),
                    1 if profile.is_demo_profile else 0,
                ),
            )
            row = conn.execute("SELECT * FROM business_profile WHERE id = 1").fetchone()
            return self._row_to_profile(row)

    def list_inventory(self, include_inactive: bool = False) -> list[InventoryItem]:
        with self._connect() as conn:
            if include_inactive:
                rows = conn.execute("SELECT * FROM inventory ORDER BY is_active DESC, name_en ASC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM inventory WHERE is_active = 1 ORDER BY name_en ASC"
                ).fetchall()
            return [self._row_to_item(r) for r in rows]

    def get_item(self, sku: str) -> Optional[InventoryItem]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
            return self._row_to_item(row) if row else None

    def create_product(self, req: ProductCreateRequest) -> InventoryItem:
        with self._connect() as conn:
            existing = conn.execute("SELECT sku FROM inventory WHERE sku = ?", (req.sku,)).fetchone()
            if existing:
                raise ProductConflictError(f"Product SKU '{req.sku}' already exists.")
            item = InventoryItem(
                sku=req.sku,
                name_en=req.name_en.strip(),
                name_te=req.name_te.strip(),
                aliases=[a.strip() for a in req.aliases if a.strip()],
                category=req.category.strip() or "General",
                unit=req.unit.strip(),
                supported_pack_sizes_g=sorted(set(p for p in req.supported_pack_sizes_g if p > 0)),
                supports_bulk=req.supports_bulk,
                stock_qty=round(req.stock_qty, 3),
                low_stock_threshold=round(req.low_stock_threshold, 3),
                unit_price_inr=req.unit_price_inr,
                is_active=True,
                is_demo_data=False,
            )
            self._insert_inventory_item(conn, item)
            saved = conn.execute("SELECT * FROM inventory WHERE sku = ?", (item.sku,)).fetchone()
            return self._row_to_item(saved)

    def update_product(self, sku: str, req: ProductUpdateRequest) -> InventoryItem:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
            if not row:
                raise NotFoundError(f"Inventory SKU '{sku}' not found.")
            current = self._row_to_item(row)

            updated = InventoryItem(
                sku=current.sku,
                name_en=req.name_en.strip() if req.name_en is not None else current.name_en,
                name_te=req.name_te.strip() if req.name_te is not None else current.name_te,
                aliases=(
                    [a.strip() for a in req.aliases if a.strip()]
                    if req.aliases is not None
                    else current.aliases
                ),
                category=req.category.strip() if req.category is not None else current.category,
                unit=req.unit.strip() if req.unit is not None else current.unit,
                supported_pack_sizes_g=(
                    sorted(set(p for p in req.supported_pack_sizes_g if p > 0))
                    if req.supported_pack_sizes_g is not None
                    else current.supported_pack_sizes_g
                ),
                supports_bulk=(
                    req.supports_bulk if req.supports_bulk is not None else current.supports_bulk
                ),
                stock_qty=(
                    round(req.stock_qty, 3) if req.stock_qty is not None else current.stock_qty
                ),
                low_stock_threshold=(
                    round(req.low_stock_threshold, 3)
                    if req.low_stock_threshold is not None
                    else current.low_stock_threshold
                ),
                unit_price_inr=(
                    req.unit_price_inr if req.unit_price_inr is not None else current.unit_price_inr
                ),
                is_active=req.is_active if req.is_active is not None else current.is_active,
                is_demo_data=False,
            )

            conn.execute(
                """
                UPDATE inventory
                SET name_en = ?, name_te = ?, aliases_json = ?, category = ?, unit = ?,
                    supported_pack_sizes_json = ?, supports_bulk = ?,
                    stock_qty = ?, low_stock_threshold = ?, unit_price_inr = ?,
                    is_active = ?, is_demo_data = ?
                WHERE sku = ?
                """,
                (
                    updated.name_en,
                    updated.name_te,
                    json.dumps(updated.aliases, ensure_ascii=False),
                    updated.category,
                    updated.unit,
                    json.dumps(updated.supported_pack_sizes_g),
                    1 if updated.supports_bulk else 0,
                    updated.stock_qty,
                    updated.low_stock_threshold,
                    updated.unit_price_inr,
                    1 if updated.is_active else 0,
                    0,
                    sku,
                ),
            )
            saved = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
            return self._row_to_item(saved)

    def adjust_stock(
        self, sku: str, delta_qty: float, client_request_id: Optional[str] = None
    ) -> InventoryItem:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            if client_request_id:
                dup = conn.execute(
                    "SELECT sku FROM restock_idempotency WHERE client_request_id = ?",
                    (client_request_id,),
                ).fetchone()
                if dup:
                    raise DuplicateRestockError(
                        f"Duplicate restock blocked: request '{client_request_id}' was already applied."
                    )
            row = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
            if not row:
                raise NotFoundError(f"Inventory SKU '{sku}' not found.")
            new_qty = round(float(row["stock_qty"]) + delta_qty, 3)
            if new_qty < 0:
                raise InsufficientStockError(
                    f"Insufficient stock for {row['name_en']} ({row['stock_qty']} {row['unit']} left)."
                )
            conn.execute(
                "UPDATE inventory SET stock_qty = ?, is_demo_data = 0 WHERE sku = ?",
                (new_qty, sku),
            )
            if client_request_id:
                conn.execute(
                    "INSERT INTO restock_idempotency (client_request_id, sku, delta_qty, created_at) VALUES (?, ?, ?, ?)",
                    (client_request_id, sku, delta_qty, now),
                )
            updated = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
            return self._row_to_item(updated)

    def create_order(self, req: OrderCreateRequest) -> OrderRecord:
        now = _utc_now_iso()
        order_id = f"ORD-{uuid.uuid4().hex[:12].upper()}"

        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")

            if req.client_request_id:
                dup = conn.execute(
                    "SELECT id FROM orders WHERE client_request_id = ?",
                    (req.client_request_id,),
                ).fetchone()
                if dup:
                    raise DuplicateOrderError(
                        f"Duplicate confirmation blocked: order '{dup['id']}' was already confirmed."
                    )

            total_inr: Optional[float] = 0.0
            has_unpriced = False
            normalized_items: list[OrderLineInput] = []
            stock_deductions: dict[str, float] = {}

            for line in req.items:
                row = conn.execute(
                    "SELECT * FROM inventory WHERE sku = ?", (line.sku,)
                ).fetchone()
                if not row:
                    raise NotFoundError(f"Product SKU '{line.sku}' is not in the shop catalog.")
                item = self._row_to_item(row)
                packed_line = compute_packing_for_line(item, line)
                stock_deductions[item.sku] = round(
                    stock_deductions.get(item.sku, 0.0) + packed_line.quantity, 3
                )
                if item.unit_price_inr is None:
                    has_unpriced = True
                elif not has_unpriced and total_inr is not None:
                    total_inr += item.unit_price_inr * packed_line.quantity
                normalized_items.append(packed_line)

            # Validate aggregate stock per SKU before updating
            for sku, total_requested in stock_deductions.items():
                row = conn.execute("SELECT * FROM inventory WHERE sku = ?", (sku,)).fetchone()
                available = float(row["stock_qty"])
                if available < total_requested:
                    raise InsufficientStockError(
                        f"Insufficient stock for {row['name_en']}: requested {total_requested} {row['unit']}, "
                        f"available {available} {row['unit']}."
                    )

            for sku, total_requested in stock_deductions.items():
                row = conn.execute("SELECT stock_qty FROM inventory WHERE sku = ?", (sku,)).fetchone()
                new_qty = round(float(row["stock_qty"]) - total_requested, 3)
                conn.execute(
                    "UPDATE inventory SET stock_qty = ? WHERE sku = ?",
                    (new_qty, sku),
                )

            final_total = None if has_unpriced else round(total_inr or 0.0, 2)
            conn.execute(
                """
                INSERT INTO orders (
                    id, customer_name, order_type, items_json, total_inr, status, notes,
                    transcript_te, source, client_request_id, is_demo_data,
                    was_edited, edited_fields_json, parse_latency_ms, time_to_confirm_ms,
                    created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    req.customer_name.strip(),
                    req.order_type,
                    json.dumps([i.model_dump() for i in normalized_items], ensure_ascii=False),
                    final_total,
                    "pending",
                    req.notes,
                    req.transcript_te,
                    req.source,
                    req.client_request_id,
                    0,
                    1 if req.was_edited else 0,
                    json.dumps(req.edited_fields, ensure_ascii=False),
                    req.parse_latency_ms,
                    req.time_to_confirm_ms,
                    now,
                    now,
                ),
            )
            saved = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return self._row_to_order(saved)

    def list_orders(self, status: Optional[OrderStatus] = None) -> list[OrderRecord]:
        with self._connect() as conn:
            if status:
                rows = conn.execute(
                    "SELECT * FROM orders WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM orders ORDER BY created_at DESC"
                ).fetchall()
            return [self._row_to_order(r) for r in rows]

    def get_order(self, order_id: str) -> Optional[OrderRecord]:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return self._row_to_order(row) if row else None

    def update_order_status(self, order_id: str, status: OrderStatus) -> OrderRecord:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not row:
                raise NotFoundError(f"Order '{order_id}' not found.")
            current_status = row["status"]
            expected_next = VALID_NEXT_ORDER_STATUS.get(current_status)
            if expected_next != status:
                raise InvalidStatusTransitionError(
                    f"Invalid status transition from '{current_status}' to '{status}'."
                )
            conn.execute(
                "UPDATE orders SET status = ?, updated_at = ? WHERE id = ?",
                (status, now, order_id),
            )
            updated = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return self._row_to_order(updated)

    def cancel_order(self, order_id: str, reason: Optional[str] = None) -> OrderRecord:
        now = _utc_now_iso()
        with self._connect() as conn:
            conn.execute("BEGIN IMMEDIATE")
            row = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not row:
                raise NotFoundError(f"Order '{order_id}' not found.")
            current_status = row["status"]
            if current_status == "cancelled":
                raise OrderCancellationError(f"Order '{order_id}' is already cancelled.")
            if current_status == "dispatched":
                raise OrderCancellationError(
                    f"Order '{order_id}' has already been dispatched and cannot be cancelled."
                )

            # Aggregate quantities per SKU before restoring once inside the transaction (H2)
            restore_by_sku: dict[str, float] = {}
            for line in json.loads(row["items_json"]):
                sku = line.get("sku")
                qty = float(line.get("quantity", 0))
                if sku and qty > 0:
                    restore_by_sku[sku] = round(restore_by_sku.get(sku, 0.0) + qty, 3)

            for sku, total_qty in restore_by_sku.items():
                inv = conn.execute("SELECT stock_qty FROM inventory WHERE sku = ?", (sku,)).fetchone()
                if inv:
                    restored = round(float(inv["stock_qty"]) + total_qty, 3)
                    conn.execute(
                        "UPDATE inventory SET stock_qty = ? WHERE sku = ?",
                        (restored, sku),
                    )

            conn.execute(
                """
                UPDATE orders
                SET status = 'cancelled', updated_at = ?, cancelled_at = ?, cancellation_reason = ?
                WHERE id = ?
                """,
                (now, now, (reason or "").strip() or None, order_id),
            )
            updated = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            return self._row_to_order(updated)

    def get_metrics(self) -> MetricsSummary:
        orders = self.list_orders()
        active_inventory = self.list_inventory(include_inactive=False)
        real_orders = [o for o in orders if not o.is_demo_data]
        ai_orders = [o for o in real_orders if o.source in ("voice", "text")]
        edited = sum(1 for o in ai_orders if o.was_edited)
        accuracy = (
            round(((len(ai_orders) - edited) / len(ai_orders)) * 100.0, 1)
            if ai_orders
            else None
        )
        latencies = [o.parse_latency_ms for o in ai_orders if o.parse_latency_ms is not None]
        confirm_times = [o.time_to_confirm_ms for o in real_orders if o.time_to_confirm_ms is not None]
        status_counts = {"pending": 0, "packing": 0, "ready": 0, "dispatched": 0}
        for o in orders:
            status_counts[o.status] = status_counts.get(o.status, 0) + 1

        low_stock_count = sum(
            1 for item in active_inventory if item.stock_qty <= item.low_stock_threshold
        )

        return MetricsSummary(
            total_orders=len(orders),
            voice_orders=len(ai_orders),
            edited_orders=edited,
            extraction_accuracy_pct=accuracy,
            avg_parse_latency_ms=int(sum(latencies) / len(latencies)) if latencies else None,
            avg_time_to_confirm_ms=(
                int(sum(confirm_times) / len(confirm_times)) if confirm_times else None
            ),
            low_stock_count=low_stock_count,
            active_product_count=len(active_inventory),
            status_counts=status_counts,
        )
