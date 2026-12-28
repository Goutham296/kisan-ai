from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional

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

# Legacy synthetic seed identifiers from v0.1 (safely migrated away without touching user records)
LEGACY_SEED_SKUS = frozenset(
    {"TEA_POWDER", "SUGAR", "MILK_PACK", "GINGER", "CARDAMOM", "PAPER_CUPS"}
)
LEGACY_SEED_ORDER_IDS = frozenset({"ORD-1001", "ORD-1002"})

DEFAULT_PILOT_PROFILE = BusinessProfile(
    shop_name="Sircilla Tea Powder Pilot (Demo)",
    shop_name_te="సిరిసిల్ల టీ పొడి పైలట్ (డెమో)",
    business_type="Tea Powder Retail & Wholesale",
    location="Sircilla, Telangana",
    owner_language="te-IN",
    currency="INR",
    is_demo_profile=True,
)

# Synthetic demonstration stock levels only; unit_price_inr is intentionally None
# so the owner configures actual shop prices (never invented).
DEFAULT_PILOT_INVENTORY: list[InventoryItem] = [
    InventoryItem(
        sku="LAMSA_MIX_TEA",
        name_en="Lamsa Mix Tea Powder",
        name_te="లమ్సా మిక్స్ టీ పొడి",
        aliases=[
            "lamsa",
            "lamsa mix",
            "lamsa tea",
            "lamsa mix tea powder",
            "లమ్సా",
            "లమ్సా మిక్స్",
            "లమ్సా టీ పొడి",
            "లంసా మిక్స్ టీ పొడి",
            "లంసా మిక్స్",
            "లంస టీ",
            "మిక్స్ టీ పొడి",
        ],
        category="Tea Powder",
        unit="kg",
        supported_pack_sizes_g=[250, 500, 1000],
        supports_bulk=True,
        stock_qty=20.0,
        low_stock_threshold=4.0,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
    InventoryItem(
        sku="REGULAR_TEA",
        name_en="Regular Tea Powder",
        name_te="సాధారణ టీ పొడి",
        aliases=[
            "regular",
            "regular tea",
            "regular tea powder",
            "normal tea",
            "plain tea",
            "tea powder",
            "సాధారణ టీ పొడి",
            "సాధారణ టీ",
            "సాదా టీ",
            "సాదా టీ పొడి",
            "రెగ్యులర్",
            "రెగ్యులర్ టీ పొడి",
            "నార్మల్ టీ పొడి",
            "మామూలు టీ పొడి",
        ],
        category="Tea Powder",
        unit="kg",
        supported_pack_sizes_g=[250, 500, 1000],
        supports_bulk=True,
        stock_qty=35.0,
        low_stock_threshold=6.0,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
    InventoryItem(
        sku="ELACHI_TEA",
        name_en="Elachi Flavour Tea Powder",
        name_te="యాలకుల ఫ్లేవర్ టీ పొడి",
        aliases=[
            "elachi",
            "elaichi",
            "elachi tea",
            "elachi flavour",
            "elachi flavour tea powder",
            "cardamom tea",
            "యాలకుల టీ పొడి",
            "యాలకుల ఫ్లేవర్ టీ పొడి",
            "ఇలాచీ టీ పొడి",
            "ఇలాచి టీ పొడి",
            "ఇలాయిచి టీ",
            "ఇలాచి చాయ్ పత్తి",
            "ఇలాచి ఫ్లేవర్",
        ],
        category="Flavoured Tea Powder",
        unit="kg",
        supported_pack_sizes_g=[250, 500, 1000],
        supports_bulk=True,
        stock_qty=12.0,
        low_stock_threshold=3.0,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
    InventoryItem(
        sku="CHOCOLATE_TEA",
        name_en="Chocolate Flavour Tea Powder",
        name_te="చాక్లెట్ ఫ్లేవర్ టీ పొడి",
        aliases=[
            "chocolate",
            "choco tea",
            "chocolate tea",
            "chocolate flavour",
            "chocolate flavour tea powder",
            "చాక్లెట్ టీ పొడి",
            "చాక్లెట్ ఫ్లేవర్ టీ పొడి",
            "కోకో టీ",
        ],
        category="Flavoured Tea Powder",
        unit="kg",
        supported_pack_sizes_g=[250, 500, 1000],
        supports_bulk=True,
        stock_qty=10.0,
        low_stock_threshold=2.5,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
    InventoryItem(
        sku="BISCUIT_TEA",
        name_en="Biscuit Flavour Tea Powder",
        name_te="బిస్కెట్ ఫ్లేవర్ టీ పొడి",
        aliases=[
            "biscuit",
            "biscuit tea",
            "biscuit flavour",
            "biscuit flavour tea powder",
            "బిస్కెట్ టీ పొడి",
            "బిస్కెట్ ఫ్లేవర్ టీ పొడి",
        ],
        category="Flavoured Tea Powder",
        unit="kg",
        supported_pack_sizes_g=[250, 500, 1000],
        supports_bulk=True,
        stock_qty=10.0,
        low_stock_threshold=2.5,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
    InventoryItem(
        sku="GREEN_TEA_PACKETS",
        name_en="Green Tea Packets",
        name_te="గ్రీన్ టీ ప్యాకెట్లు",
        aliases=[
            "green tea",
            "green tea packet",
            "green tea packets",
            "green tea bags",
            "గ్రీన్ టీ",
            "గ్రీన్ టీ ప్యాకెట్",
            "గ్రీన్ టీ ప్యాకెట్లు",
            "పచ్చ టీ ప్యాకెట్లు",
            "గ్రీన్ టీ సాచెట్",
            "గ్రీన్ టీ ప్యాక్",
        ],
        category="Green Tea",
        unit="packet",
        supported_pack_sizes_g=[],
        supports_bulk=False,
        stock_qty=24.0,
        low_stock_threshold=5.0,
        unit_price_inr=None,
        is_active=True,
        is_demo_data=True,
    ),
]


class InsufficientStockError(ValueError):
    """Raised when confirming an order would make inventory stock negative."""


class InvalidPackingError(ValueError):
    """Raised when requested packet size, bulk mode, or unit quantity is invalid for a product."""


class DuplicateOrderError(ValueError):
    """Raised when an order with the same client_request_id was already confirmed."""


class ProductConflictError(ValueError):
    """Raised when creating a product with an existing SKU."""


class OrderCancellationError(ValueError):
    """Raised when an order cannot be cancelled (e.g., already cancelled or dispatched)."""


class InvalidStatusTransitionError(ValueError):
    """Raised when an order status change violates pending -> packing -> ready -> dispatched."""


class DuplicateRestockError(ValueError):
    """Raised when a restock with the same client_request_id was already applied."""


class NotFoundError(LookupError):
    """Raised when an order or inventory SKU does not exist."""


VALID_NEXT_ORDER_STATUS: dict[str, str] = {
    "pending": "packing",
    "packing": "ready",
    "ready": "dispatched",
}

DECIMAL_WEIGHT_UNITS = frozenset({"kg", "g", "gm", "gram", "l", "litre", "liter", "ml"})

UNIT_CANONICAL_MAP: dict[str, str] = {
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "కిలో": "kg",
    "కిలోలు": "kg",
    "కేజీ": "kg",
    "కేజీలు": "kg",
    "g": "g",
    "gm": "g",
    "gms": "g",
    "gram": "g",
    "grams": "g",
    "గ్రాము": "g",
    "గ్రాములు": "g",
    "packet": "packet",
    "packets": "packet",
    "pkt": "packet",
    "pkts": "packet",
    "pack": "packet",
    "packs": "packet",
    "ప్యాకెట్": "packet",
    "ప్యాకెట్లు": "packet",
}


def normalize_unit(raw_unit: str) -> str:
    """Canonicalize singular/plural and Telugu/English unit variants deterministically."""
    cleaned = raw_unit.strip().lower()
    return UNIT_CANONICAL_MAP.get(cleaned, cleaned)


def compute_packing_for_line(item: InventoryItem, line: OrderLineInput) -> OrderLineInput:
    """Deterministic backend packing & unit calculation for retail, wholesale, and packet items."""
    if not item.is_active:
        raise InvalidPackingError(f"Product '{item.name_en}' is currently inactive.")

    norm_unit = item.unit.strip().lower()

    if line.is_bulk:
        if not item.supports_bulk:
            raise InvalidPackingError(
                f"'{item.name_en}' does not support bulk orders (tracked in {item.unit}s)."
            )
        return OrderLineInput(
            sku=item.sku,
            item_name=item.name_en,
            quantity=round(line.quantity, 3),
            unit=item.unit,
            pack_size_g=None,
            is_bulk=True,
            packet_count=None,
            packing_summary=f"Bulk {round(line.quantity, 3):g} {item.unit}",
        )

    # Weight-based products with configured packet sizes (e.g., 250g, 500g, 1000g)
    if norm_unit == "kg" and item.supported_pack_sizes_g:
        pack_g = line.pack_size_g
        if pack_g is None:
            total_g = round(line.quantity * 1000)
            for candidate in sorted(item.supported_pack_sizes_g, reverse=True):
                if total_g % candidate == 0:
                    pack_g = candidate
                    break
            if pack_g is None:
                raise InvalidPackingError(
                    f"Quantity {line.quantity} kg of '{item.name_en}' cannot be evenly packed "
                    f"into supported sizes {item.supported_pack_sizes_g} g. Choose bulk or an exact pack size."
                )

        if pack_g not in item.supported_pack_sizes_g:
            raise InvalidPackingError(
                f"Unsupported packet size {pack_g} g for '{item.name_en}'. "
                f"Supported sizes: {item.supported_pack_sizes_g} g."
            )

        total_g = round(line.quantity * 1000)
        if total_g <= 0 or total_g % pack_g != 0:
            raise InvalidPackingError(
                f"Quantity {line.quantity} kg ({total_g} g) is not evenly divisible into {pack_g} g packets."
            )
        packet_count = total_g // pack_g
        pack_label = "1 kg" if pack_g == 1000 else f"{pack_g} g"
        return OrderLineInput(
            sku=item.sku,
            item_name=item.name_en,
            quantity=round(line.quantity, 3),
            unit=item.unit,
            pack_size_g=pack_g,
            is_bulk=False,
            packet_count=packet_count,
            packing_summary=f"{packet_count} × {pack_label} pack{'s' if packet_count != 1 else ''}",
        )

    # Weight/volume products without configured packet sizes allow decimal quantities (M3)
    if norm_unit in DECIMAL_WEIGHT_UNITS:
        if line.pack_size_g is not None:
            raise InvalidPackingError(
                f"'{item.name_en}' has no configured gram packet sizes."
            )
        qty = round(line.quantity, 3)
        return OrderLineInput(
            sku=item.sku,
            item_name=item.name_en,
            quantity=qty,
            unit=item.unit,
            pack_size_g=None,
            is_bulk=False,
            packet_count=None,
            packing_summary=f"{qty:g} {item.unit}",
        )

    # Discrete packet/unit products (e.g., Green Tea Packets)
    if line.pack_size_g is not None:
        raise InvalidPackingError(
            f"'{item.name_en}' is tracked by {item.unit}, not custom gram packet sizes."
        )
    if abs(line.quantity - round(line.quantity)) > 1e-6:
        raise InvalidPackingError(
            f"Quantity for '{item.name_en}' must be a whole number of {item.unit}s."
        )
    count = int(round(line.quantity))
    return OrderLineInput(
        sku=item.sku,
        item_name=item.name_en,
        quantity=float(count),
        unit=item.unit,
        pack_size_g=None,
        is_bulk=False,
        packet_count=count,
        packing_summary=f"{count} {item.unit}{'s' if count != 1 else ''}",
    )


class ShopRepository(ABC):
    @abstractmethod
    def seed_if_empty(self, seed_demo_orders: bool = False) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_business_profile(self) -> BusinessProfile:
        raise NotImplementedError

    @abstractmethod
    def update_business_profile(self, profile: BusinessProfile) -> BusinessProfile:
        raise NotImplementedError

    @abstractmethod
    def list_inventory(self, include_inactive: bool = False) -> list[InventoryItem]:
        raise NotImplementedError

    @abstractmethod
    def get_item(self, sku: str) -> Optional[InventoryItem]:
        raise NotImplementedError

    @abstractmethod
    def create_product(self, req: ProductCreateRequest) -> InventoryItem:
        raise NotImplementedError

    @abstractmethod
    def update_product(self, sku: str, req: ProductUpdateRequest) -> InventoryItem:
        raise NotImplementedError

    @abstractmethod
    def adjust_stock(
        self, sku: str, delta_qty: float, client_request_id: Optional[str] = None
    ) -> InventoryItem:
        raise NotImplementedError

    @abstractmethod
    def create_order(self, req: OrderCreateRequest) -> OrderRecord:
        raise NotImplementedError

    @abstractmethod
    def list_orders(self, status: Optional[OrderStatus] = None) -> list[OrderRecord]:
        raise NotImplementedError

    @abstractmethod
    def get_order(self, order_id: str) -> Optional[OrderRecord]:
        raise NotImplementedError

    @abstractmethod
    def update_order_status(self, order_id: str, status: OrderStatus) -> OrderRecord:
        raise NotImplementedError

    @abstractmethod
    def cancel_order(self, order_id: str, reason: Optional[str] = None) -> OrderRecord:
        raise NotImplementedError

    @abstractmethod
    def get_metrics(self) -> MetricsSummary:
        raise NotImplementedError
