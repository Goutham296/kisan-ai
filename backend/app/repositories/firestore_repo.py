from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Optional

from app.repositories.base import (
    DEFAULT_PILOT_INVENTORY,
    DEFAULT_PILOT_PROFILE,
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


class FirestoreShopRepository(ShopRepository):
    """Production Google Cloud Firestore adapter (Native mode).

    Activated when STORAGE_BACKEND=firestore on Google Cloud Run.
    """

    def __init__(self, project_id: str = "", database: str = "(default)") -> None:
        from google.cloud import firestore  # Lazy import so local SQLite dev needs no GCP credentials

        self._firestore = firestore
        kwargs = {"database": database}
        if project_id:
            kwargs["project"] = project_id
        self._client = firestore.Client(**kwargs)
        self._profile_doc = self._client.collection("config").document("business_profile")
        self._inventory_col = self._client.collection("inventory")
        self._orders_col = self._client.collection("orders")
        self._idempotency_col = self._client.collection("order_idempotency")
        self._restock_idempotency_col = self._client.collection("restock_idempotency")

    def seed_if_empty(self, seed_demo_orders: bool = False) -> None:
        if not self._profile_doc.get().exists:
            self._profile_doc.set(DEFAULT_PILOT_PROFILE.model_dump())

        existing = list(self._inventory_col.limit(1).stream())
        if existing:
            return
        batch = self._client.batch()
        for item in DEFAULT_PILOT_INVENTORY:
            batch.set(self._inventory_col.document(item.sku), item.model_dump())
        batch.commit()

    def get_business_profile(self) -> BusinessProfile:
        snap = self._profile_doc.get()
        return BusinessProfile(**snap.to_dict()) if snap.exists else DEFAULT_PILOT_PROFILE

    def update_business_profile(self, profile: BusinessProfile) -> BusinessProfile:
        self._profile_doc.set(profile.model_dump())
        return profile

    def list_inventory(self, include_inactive: bool = False) -> list[InventoryItem]:
        docs = self._inventory_col.stream()
        items = [InventoryItem(**doc.to_dict()) for doc in docs]
        if not include_inactive:
            items = [i for i in items if i.is_active]
        return sorted(items, key=lambda i: (not i.is_active, i.name_en))

    def get_item(self, sku: str) -> Optional[InventoryItem]:
        snap = self._inventory_col.document(sku).get()
        return InventoryItem(**snap.to_dict()) if snap.exists else None

    def create_product(self, req: ProductCreateRequest) -> InventoryItem:
        doc_ref = self._inventory_col.document(req.sku)
        if doc_ref.get().exists:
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
        doc_ref.set(item.model_dump())
        return item

    def update_product(self, sku: str, req: ProductUpdateRequest) -> InventoryItem:
        doc_ref = self._inventory_col.document(sku)
        changes = req.model_dump(exclude_none=True)
        changes["is_demo_data"] = False

        @self._firestore.transactional
        def _txn(transaction):
            snap = doc_ref.get(transaction=transaction)
            if not snap.exists:
                raise NotFoundError(f"Inventory SKU '{sku}' not found.")
            current = InventoryItem(**snap.to_dict())
            transaction.update(doc_ref, changes)
            return current.model_copy(update=changes)

        return _txn(self._client.transaction())

    def adjust_stock(
        self, sku: str, delta_qty: float, client_request_id: Optional[str] = None
    ) -> InventoryItem:
        doc_ref = self._inventory_col.document(sku)
        now = _utc_now_iso()

        @self._firestore.transactional
        def _txn(transaction):
            if client_request_id:
                idem_ref = self._restock_idempotency_col.document(client_request_id)
                if idem_ref.get(transaction=transaction).exists:
                    raise DuplicateRestockError(
                        f"Duplicate restock blocked: request '{client_request_id}' was already applied."
                    )
            snap = doc_ref.get(transaction=transaction)
            if not snap.exists:
                raise NotFoundError(f"Inventory SKU '{sku}' not found.")
            data = snap.to_dict()
            new_qty = round(float(data["stock_qty"]) + delta_qty, 3)
            if new_qty < 0:
                raise InsufficientStockError(
                    f"Insufficient stock for {data['name_en']} ({data['stock_qty']} {data['unit']} left)."
                )
            transaction.update(doc_ref, {"stock_qty": new_qty, "is_demo_data": False})
            if client_request_id:
                transaction.set(
                    self._restock_idempotency_col.document(client_request_id),
                    {"sku": sku, "delta_qty": delta_qty, "created_at": now},
                )
            data["stock_qty"] = new_qty
            data["is_demo_data"] = False
            return InventoryItem(**data)

        return _txn(self._client.transaction())

    def create_order(self, req: OrderCreateRequest) -> OrderRecord:
        now = _utc_now_iso()
        order_id = f"ORD-{uuid.uuid4().hex[:12].upper()}"
        order_ref = self._orders_col.document(order_id)

        @self._firestore.transactional
        def _txn(transaction):
            if req.client_request_id:
                idem_ref = self._idempotency_col.document(req.client_request_id)
                idem_snap = idem_ref.get(transaction=transaction)
                if idem_snap.exists:
                    existing_id = idem_snap.to_dict().get("order_id", "unknown")
                    raise DuplicateOrderError(
                        f"Duplicate confirmation blocked: order '{existing_id}' was already confirmed."
                    )

            total_inr: Optional[float] = 0.0
            has_unpriced = False
            normalized_items: list[OrderLineInput] = []
            stock_deductions: dict[str, float] = {}
            snaps_by_sku: dict[str, tuple[object, InventoryItem]] = {}

            for line in req.items:
                if line.sku not in snaps_by_sku:
                    inv_ref = self._inventory_col.document(line.sku)
                    snap = inv_ref.get(transaction=transaction)
                    if not snap.exists:
                        raise NotFoundError(f"Product SKU '{line.sku}' is not in the shop catalog.")
                    snaps_by_sku[line.sku] = (inv_ref, InventoryItem(**snap.to_dict()))
                _, item = snaps_by_sku[line.sku]
                packed_line = compute_packing_for_line(item, line)
                stock_deductions[item.sku] = round(
                    stock_deductions.get(item.sku, 0.0) + packed_line.quantity, 3
                )
                if item.unit_price_inr is None:
                    has_unpriced = True
                elif not has_unpriced and total_inr is not None:
                    total_inr += item.unit_price_inr * packed_line.quantity
                normalized_items.append(packed_line)

            for sku, total_requested in stock_deductions.items():
                inv_ref, item = snaps_by_sku[sku]
                if item.stock_qty < total_requested:
                    raise InsufficientStockError(
                        f"Insufficient stock for {item.name_en}: requested {total_requested} {item.unit}, "
                        f"available {item.stock_qty} {item.unit}."
                    )
                transaction.update(inv_ref, {"stock_qty": round(item.stock_qty - total_requested, 3)})

            record = OrderRecord(
                id=order_id,
                customer_name=req.customer_name.strip(),
                order_type=req.order_type,
                items=normalized_items,
                total_inr=None if has_unpriced else round(total_inr or 0.0, 2),
                status="pending",
                notes=req.notes,
                transcript_te=req.transcript_te,
                source=req.source,
                client_request_id=req.client_request_id,
                is_demo_data=False,
                was_edited=req.was_edited,
                edited_fields=req.edited_fields,
                parse_latency_ms=req.parse_latency_ms,
                time_to_confirm_ms=req.time_to_confirm_ms,
                created_at=now,
                updated_at=now,
            )
            transaction.set(order_ref, record.model_dump())
            if req.client_request_id:
                transaction.set(
                    self._idempotency_col.document(req.client_request_id),
                    {"order_id": order_id, "created_at": now},
                )
            return record

        return _txn(self._client.transaction())

    def list_orders(self, status: Optional[OrderStatus] = None) -> list[OrderRecord]:
        query = self._orders_col
        if status:
            query = query.where("status", "==", status)
        orders = [OrderRecord(**doc.to_dict()) for doc in query.stream()]
        return sorted(orders, key=lambda o: o.created_at, reverse=True)

    def get_order(self, order_id: str) -> Optional[OrderRecord]:
        snap = self._orders_col.document(order_id).get()
        return OrderRecord(**snap.to_dict()) if snap.exists else None

    def update_order_status(self, order_id: str, status: OrderStatus) -> OrderRecord:
        doc_ref = self._orders_col.document(order_id)
        now = _utc_now_iso()

        @self._firestore.transactional
        def _txn(transaction):
            snap = doc_ref.get(transaction=transaction)
            if not snap.exists:
                raise NotFoundError(f"Order '{order_id}' not found.")
            data = snap.to_dict()
            current_status = data.get("status", "")
            if VALID_NEXT_ORDER_STATUS.get(current_status) != status:
                raise InvalidStatusTransitionError(
                    f"Invalid status transition from '{current_status}' to '{status}'."
                )
            transaction.update(doc_ref, {"status": status, "updated_at": now})
            data["status"] = status
            data["updated_at"] = now
            return OrderRecord(**data)

        return _txn(self._client.transaction())

    def cancel_order(self, order_id: str, reason: Optional[str] = None) -> OrderRecord:
        doc_ref = self._orders_col.document(order_id)
        now = _utc_now_iso()

        @self._firestore.transactional
        def _txn(transaction):
            snap = doc_ref.get(transaction=transaction)
            if not snap.exists:
                raise NotFoundError(f"Order '{order_id}' not found.")
            data = snap.to_dict()
            status = data.get("status")
            if status == "cancelled":
                raise OrderCancellationError(f"Order '{order_id}' is already cancelled.")
            if status == "dispatched":
                raise OrderCancellationError(
                    f"Order '{order_id}' has already been dispatched and cannot be cancelled."
                )

            # Aggregate quantities per SKU before reading/updating each SKU once (H2)
            restore_by_sku: dict[str, float] = {}
            for line in data.get("items", []):
                sku = line.get("sku")
                qty = float(line.get("quantity", 0))
                if sku and qty > 0:
                    restore_by_sku[sku] = round(restore_by_sku.get(sku, 0.0) + qty, 3)

            restores = []
            for sku, total_qty in restore_by_sku.items():
                inv_ref = self._inventory_col.document(sku)
                inv_snap = inv_ref.get(transaction=transaction)
                if inv_snap.exists:
                    curr = float(inv_snap.to_dict().get("stock_qty", 0))
                    restores.append((inv_ref, round(curr + total_qty, 3)))

            for inv_ref, restored_qty in restores:
                transaction.update(inv_ref, {"stock_qty": restored_qty})

            clean_reason = (reason or "").strip() or None
            transaction.update(
                doc_ref,
                {
                    "status": "cancelled",
                    "updated_at": now,
                    "cancelled_at": now,
                    "cancellation_reason": clean_reason,
                },
            )
            data["status"] = "cancelled"
            data["updated_at"] = now
            data["cancelled_at"] = now
            data["cancellation_reason"] = clean_reason
            return OrderRecord(**data)

        return _txn(self._client.transaction())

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
