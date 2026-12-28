from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field

OrderStatus = Literal["pending", "packing", "ready", "dispatched", "cancelled"]
OrderType = Literal["retail", "wholesale"]
VoiceIntent = Literal[
    "create_order",
    "check_stock",
    "update_order_status",
    "add_stock",
    "unknown",
]
OrderSource = Literal["voice", "text", "manual"]

CLIENT_REQ_ID_PATTERN = r"^[A-Za-z0-9._:-]{1,120}$"


class AuthStatusResponse(BaseModel):
    authenticated: bool
    role: Optional[Literal["owner", "demo"]] = None
    pin_configured: bool
    csrf_token: Optional[str] = None
    expires_at: Optional[int] = None


class PinLoginRequest(BaseModel):
    pin: str = Field(..., pattern=r"^\d{6}$", description="6-digit numeric owner PIN")


class BusinessProfile(BaseModel):
    shop_name: str = Field(..., min_length=1, max_length=120)
    shop_name_te: str = Field(default="", max_length=160)
    business_type: str = Field(..., min_length=1, max_length=120)
    location: str = Field(default="", max_length=120)
    owner_language: str = Field(default="te-IN", max_length=20)
    currency: str = Field(default="INR", max_length=10)
    is_demo_profile: bool = True


class InventoryItem(BaseModel):
    sku: str
    name_en: str
    name_te: str
    aliases: list[str] = Field(default_factory=list)
    category: str = "General"
    unit: str = "kg"
    supported_pack_sizes_g: list[int] = Field(default_factory=list)
    supports_bulk: bool = False
    stock_qty: float = 0.0
    low_stock_threshold: float = 2.0
    unit_price_inr: Optional[float] = None
    is_active: bool = True
    is_demo_data: bool = False


class ProductCreateRequest(BaseModel):
    sku: str = Field(..., min_length=2, max_length=48, pattern=r"^[A-Z0-9_]+$")
    name_en: str = Field(..., min_length=1, max_length=120)
    name_te: str = Field(default="", max_length=160)
    aliases: list[str] = Field(default_factory=list)
    category: str = Field(default="General", max_length=60)
    unit: str = Field(default="kg", min_length=1, max_length=24)
    supported_pack_sizes_g: list[int] = Field(default_factory=list)
    supports_bulk: bool = False
    stock_qty: float = Field(default=0.0, ge=0.0, le=100_000.0, allow_inf_nan=False)
    low_stock_threshold: float = Field(default=2.0, ge=0.0, le=100_000.0, allow_inf_nan=False)
    unit_price_inr: Optional[float] = Field(default=None, ge=0.0, le=100_000.0, allow_inf_nan=False)


class ProductUpdateRequest(BaseModel):
    name_en: Optional[str] = Field(default=None, min_length=1, max_length=120)
    name_te: Optional[str] = Field(default=None, max_length=160)
    aliases: Optional[list[str]] = None
    category: Optional[str] = Field(default=None, max_length=60)
    unit: Optional[str] = Field(default=None, min_length=1, max_length=24)
    supported_pack_sizes_g: Optional[list[int]] = None
    supports_bulk: Optional[bool] = None
    stock_qty: Optional[float] = Field(default=None, ge=0.0, le=100_000.0, allow_inf_nan=False)
    low_stock_threshold: Optional[float] = Field(default=None, ge=0.0, le=100_000.0, allow_inf_nan=False)
    unit_price_inr: Optional[float] = Field(default=None, ge=0.0, le=100_000.0, allow_inf_nan=False)
    is_active: Optional[bool] = None


class RestockRequest(BaseModel):
    sku: str = Field(..., min_length=2, max_length=48)
    delta_qty: float = Field(
        ...,
        ge=0.01,
        le=100_000.0,
        allow_inf_nan=False,
        description="Positive finite quantity to add to stock",
    )
    note: Optional[str] = Field(default=None, max_length=240)
    client_request_id: Optional[str] = Field(default=None, pattern=CLIENT_REQ_ID_PATTERN)


class ParsedOrderItem(BaseModel):
    sku: str = Field(
        description="Matched active SKU from the business catalog, or UNKNOWN if not sold by this shop."
    )
    item_name: str = Field(description="Human-readable product name.")
    quantity: float = Field(
        ge=0.01,
        le=100_000.0,
        allow_inf_nan=False,
        description="Requested numeric quantity in the product's unit.",
    )
    unit: str = Field(description="Unit of measure matching the product catalog (e.g., kg, packet).")
    pack_size_g: Optional[int] = Field(
        default=None,
        description="Packet size in grams (e.g., 250, 500, 1000) when packed by weight; null for bulk or discrete packet items.",
    )
    is_bulk: bool = Field(
        default=False,
        description="True when the customer requested loose/bulk packing instead of retail packets.",
    )


class ParsedVoiceCommand(BaseModel):
    intent: VoiceIntent = Field(description="Detected business intent of the shop owner.")
    order_type: OrderType = Field(
        default="retail",
        description="retail for regular customer orders; wholesale for bulk/shop/hotel/dealer orders.",
    )
    customer_name: Optional[str] = Field(
        default=None, description="Customer or buyer name if placing or updating an order."
    )
    items: list[ParsedOrderItem] = Field(
        default_factory=list, description="Extracted order or stock items."
    )
    target_status: Optional[OrderStatus] = Field(
        default=None, description="Target packing status when intent is update_order_status."
    )
    notes: Optional[str] = Field(default=None, description="Optional delivery or packing notes.")
    transcript_te: str = Field(
        description="Transcript of the instruction in Telugu script (or original text)."
    )
    transcript_en: str = Field(description="Clear English translation of the instruction.")
    confirmation_te: str = Field(
        description="Short, polite Telugu confirmation prompt for the shop owner to review."
    )
    confirmation_en: str = Field(
        description="Short English confirmation summary for the shop owner."
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Model confidence score between 0 and 1."
    )
    needs_clarification: bool = Field(
        default=False,
        description="True if product, flavour, quantity, or packet size is ambiguous or unsupported.",
    )
    clarification_question_te: Optional[str] = Field(
        default=None,
        description="Telugu clarification question when needs_clarification is True.",
    )


class TextParseRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1000)


class CalculatedPackingLine(BaseModel):
    sku: str
    item_name: str
    quantity: float
    unit: str
    pack_size_g: Optional[int] = None
    is_bulk: bool = False
    packet_count: Optional[int] = None
    packing_summary: str


class VoiceParseResponse(BaseModel):
    parsed: ParsedVoiceCommand
    parse_latency_ms: int
    model_used: str
    stock_warnings: list[str] = Field(default_factory=list)
    unsupported_items: list[str] = Field(default_factory=list)
    packing_preview: list[CalculatedPackingLine] = Field(default_factory=list)
    stock_enquiry_items: list[InventoryItem] = Field(default_factory=list)
    proposed_total_inr: Optional[float] = None


class OrderLineInput(BaseModel):
    sku: str = Field(..., min_length=1, max_length=48)
    item_name: str = Field(..., min_length=1, max_length=120)
    quantity: float = Field(..., ge=0.01, le=100_000.0, allow_inf_nan=False)
    unit: str = Field(..., min_length=1, max_length=24)
    pack_size_g: Optional[int] = Field(default=None, ge=1, le=100_000)
    is_bulk: bool = False
    packet_count: Optional[int] = None
    packing_summary: Optional[str] = None


class OrderCreateRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=120)
    order_type: OrderType = "retail"
    items: list[OrderLineInput] = Field(..., min_length=1)
    notes: Optional[str] = Field(default=None, max_length=300)
    transcript_te: Optional[str] = Field(default=None, max_length=1000)
    source: OrderSource = "voice"
    client_request_id: Optional[str] = Field(default=None, pattern=CLIENT_REQ_ID_PATTERN)
    was_edited: bool = False
    edited_fields: list[str] = Field(default_factory=list)
    parse_latency_ms: Optional[int] = None
    time_to_confirm_ms: Optional[int] = None


class OrderCancelRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=240)


class OrderRecord(BaseModel):
    id: str
    customer_name: str
    order_type: OrderType = "retail"
    items: list[OrderLineInput]
    total_inr: Optional[float] = None
    status: OrderStatus
    notes: Optional[str] = None
    transcript_te: Optional[str] = None
    source: OrderSource
    client_request_id: Optional[str] = None
    is_demo_data: bool = False
    was_edited: bool = False
    edited_fields: list[str] = Field(default_factory=list)
    parse_latency_ms: Optional[int] = None
    time_to_confirm_ms: Optional[int] = None
    created_at: str
    updated_at: str
    cancelled_at: Optional[str] = None
    cancellation_reason: Optional[str] = None


class OrderStatusUpdateRequest(BaseModel):
    status: Literal["pending", "packing", "ready", "dispatched"]


class MetricsSummary(BaseModel):
    total_orders: int
    voice_orders: int
    edited_orders: int
    extraction_accuracy_pct: Optional[float] = None
    avg_parse_latency_ms: Optional[int] = None
    avg_time_to_confirm_ms: Optional[int] = None
    low_stock_count: int
    active_product_count: int
    status_counts: dict[str, int]
