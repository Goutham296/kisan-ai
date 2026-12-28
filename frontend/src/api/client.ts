import type {
  AuthStatus,
  BusinessProfile,
  HealthStatus,
  InventoryItem,
  MetricsSummary,
  OrderCreatePayload,
  OrderRecord,
  ProductCreatePayload,
  ProductUpdatePayload,
  VoiceParseResponse,
} from "../types";

let csrfTokenCache = "";

export function setCsrfToken(token: string | null) {
  csrfTokenCache = token || "";
}

function getCsrfHeaders(): Record<string, string> {
  return csrfTokenCache ? { "X-CSRF-Token": csrfTokenCache } : {};
}

async function handleResponse<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && typeof body.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  getAuthStatus: () =>
    fetch("/api/auth/me", { credentials: "include" }).then((r) => handleResponse<AuthStatus>(r)),
  setupPin: (pin: string) =>
    fetch("/api/auth/setup-pin", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin }),
    }).then((r) => handleResponse<AuthStatus>(r)),
  loginWithPin: (pin: string) =>
    fetch("/api/auth/login", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ pin }),
    }).then((r) => handleResponse<AuthStatus>(r)),
  enterDemoMode: () =>
    fetch("/api/auth/demo-login", {
      method: "POST",
      credentials: "include",
    }).then((r) => handleResponse<AuthStatus>(r)),
  logout: () =>
    fetch("/api/auth/logout", {
      method: "POST",
      credentials: "include",
    }).then((r) => handleResponse<AuthStatus>(r)),

  getHealth: () => fetch("/api/health").then((r) => handleResponse<HealthStatus>(r)),
  getBusinessProfile: () =>
    fetch("/api/business-profile", { credentials: "include" }).then((r) =>
      handleResponse<BusinessProfile>(r)
    ),
  updateBusinessProfile: (payload: BusinessProfile) =>
    fetch("/api/business-profile", {
      method: "PUT",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify(payload),
    }).then((r) => handleResponse<BusinessProfile>(r)),

  getInventory: (includeInactive = false) =>
    fetch(`/api/inventory?include_inactive=${includeInactive ? "true" : "false"}`, {
      credentials: "include",
    }).then((r) => handleResponse<InventoryItem[]>(r)),
  createProduct: (payload: ProductCreatePayload) =>
    fetch("/api/inventory", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify(payload),
    }).then((r) => handleResponse<InventoryItem>(r)),
  updateProduct: (sku: string, payload: ProductUpdatePayload) =>
    fetch(`/api/inventory/${sku}`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify(payload),
    }).then((r) => handleResponse<InventoryItem>(r)),

  getOrders: () =>
    fetch("/api/orders", { credentials: "include" }).then((r) => handleResponse<OrderRecord[]>(r)),
  getMetrics: () =>
    fetch("/api/metrics", { credentials: "include" }).then((r) =>
      handleResponse<MetricsSummary>(r)
    ),

  parseAudio: async (blob: Blob, mimeType: string): Promise<VoiceParseResponse> => {
    const ext = mimeType.includes("mp4") ? "mp4" : mimeType.includes("ogg") ? "ogg" : "webm";
    const form = new FormData();
    form.append("audio", blob, `voice-order.${ext}`);
    const res = await fetch("/api/voice/parse-audio", {
      method: "POST",
      credentials: "include",
      headers: getCsrfHeaders(),
      body: form,
    });
    return handleResponse<VoiceParseResponse>(res);
  },

  parseText: async (text: string): Promise<VoiceParseResponse> => {
    const res = await fetch("/api/voice/parse-text", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify({ text }),
    });
    return handleResponse<VoiceParseResponse>(res);
  },

  confirmOrder: async (payload: OrderCreatePayload): Promise<OrderRecord> => {
    const res = await fetch("/api/orders/confirm", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify(payload),
    });
    return handleResponse<OrderRecord>(res);
  },

  updateOrderStatus: async (
    orderId: string,
    status: "pending" | "packing" | "ready" | "dispatched"
  ): Promise<OrderRecord> => {
    const res = await fetch(`/api/orders/${orderId}/status`, {
      method: "PATCH",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify({ status }),
    });
    return handleResponse<OrderRecord>(res);
  },

  cancelOrder: async (orderId: string, reason?: string): Promise<OrderRecord> => {
    const res = await fetch(`/api/orders/${orderId}/cancel`, {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify({ reason: reason || null }),
    });
    return handleResponse<OrderRecord>(res);
  },

  restockItem: async (
    sku: string,
    delta_qty: number,
    client_request_id?: string
  ): Promise<InventoryItem> => {
    const res = await fetch("/api/inventory/restock", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json", ...getCsrfHeaders() },
      body: JSON.stringify({ sku, delta_qty, client_request_id: client_request_id || null }),
    });
    return handleResponse<InventoryItem>(res);
  },
};
