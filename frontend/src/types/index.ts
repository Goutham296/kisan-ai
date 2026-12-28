export type OrderStatus = "pending" | "packing" | "ready" | "dispatched" | "cancelled";
export type OrderType = "retail" | "wholesale";
export type VoiceIntent =
  | "create_order"
  | "check_stock"
  | "update_order_status"
  | "add_stock"
  | "unknown";
export type OrderSource = "voice" | "text" | "manual";

export interface AuthStatus {
  authenticated: boolean;
  role: "owner" | "demo" | null;
  pin_configured: boolean;
  csrf_token: string | null;
  expires_at: number | null;
}

export interface HealthStatus {
  status: string;
  app: string;
  storage_backend: string;
  gemini_configured: boolean;
  gemini_model: string;
}

export interface BusinessProfile {
  shop_name: string;
  shop_name_te: string;
  business_type: string;
  location: string;
  owner_language: string;
  currency: string;
  is_demo_profile: boolean;
}

export interface InventoryItem {
  sku: string;
  name_en: string;
  name_te: string;
  aliases: string[];
  category: string;
  unit: string;
  supported_pack_sizes_g: number[];
  supports_bulk: boolean;
  stock_qty: number;
  low_stock_threshold: number;
  unit_price_inr: number | null;
  is_active: boolean;
  is_demo_data: boolean;
}

export interface ProductCreatePayload {
  sku: string;
  name_en: string;
  name_te: string;
  aliases: string[];
  category: string;
  unit: string;
  supported_pack_sizes_g: number[];
  supports_bulk: boolean;
  stock_qty: number;
  low_stock_threshold: number;
  unit_price_inr: number | null;
}

export interface ProductUpdatePayload {
  name_en?: string;
  name_te?: string;
  aliases?: string[];
  category?: string;
  unit?: string;
  supported_pack_sizes_g?: number[];
  supports_bulk?: boolean;
  stock_qty?: number;
  low_stock_threshold?: number;
  unit_price_inr?: number | null;
  is_active?: boolean;
}

export interface OrderLineItem {
  sku: string;
  item_name: string;
  quantity: number;
  unit: string;
  pack_size_g?: number | null;
  is_bulk?: boolean;
  packet_count?: number | null;
  packing_summary?: string | null;
}

export interface ParsedVoiceCommand {
  intent: VoiceIntent;
  order_type: OrderType;
  customer_name: string | null;
  items: OrderLineItem[];
  target_status: OrderStatus | null;
  notes: string | null;
  transcript_te: string;
  transcript_en: string;
  confirmation_te: string;
  confirmation_en: string;
  confidence: number;
  needs_clarification: boolean;
  clarification_question_te: string | null;
}

export interface CalculatedPackingLine {
  sku: string;
  item_name: string;
  quantity: number;
  unit: string;
  pack_size_g: number | null;
  is_bulk: boolean;
  packet_count: number | null;
  packing_summary: string;
}

export interface VoiceParseResponse {
  parsed: ParsedVoiceCommand;
  parse_latency_ms: number;
  model_used: string;
  stock_warnings: string[];
  unsupported_items: string[];
  packing_preview: CalculatedPackingLine[];
  stock_enquiry_items: InventoryItem[];
  proposed_total_inr: number | null;
}

export interface OrderCreatePayload {
  customer_name: string;
  order_type: OrderType;
  items: OrderLineItem[];
  notes?: string | null;
  transcript_te?: string | null;
  source: OrderSource;
  client_request_id?: string | null;
  was_edited: boolean;
  edited_fields: string[];
  parse_latency_ms?: number | null;
  time_to_confirm_ms?: number | null;
}

export interface OrderRecord {
  id: string;
  customer_name: string;
  order_type: OrderType;
  items: OrderLineItem[];
  total_inr: number | null;
  status: OrderStatus;
  notes: string | null;
  transcript_te: string | null;
  source: OrderSource;
  client_request_id: string | null;
  is_demo_data: boolean;
  was_edited: boolean;
  edited_fields: string[];
  parse_latency_ms: number | null;
  time_to_confirm_ms: number | null;
  created_at: string;
  updated_at: string;
  cancelled_at: string | null;
  cancellation_reason: string | null;
}

export interface MetricsSummary {
  total_orders: number;
  voice_orders: number;
  edited_orders: number;
  extraction_accuracy_pct: number | null;
  avg_parse_latency_ms: number | null;
  avg_time_to_confirm_ms: number | null;
  low_stock_count: number;
  active_product_count: number;
  status_counts: Record<string, number>;
}
