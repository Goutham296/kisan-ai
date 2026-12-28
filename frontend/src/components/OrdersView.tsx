import { useState } from "react";
import { Ban, CheckCircle2, ClipboardList } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type { OrderRecord, OrderStatus } from "../types";

interface OrdersViewProps {
  lang: Lang;
  t: TranslationKeys;
  orders: OrderRecord[];
  onCancelOrder: (orderId: string, reason?: string) => Promise<void>;
}

const STATUS_FILTERS: (OrderStatus | "all")[] = [
  "all",
  "pending",
  "packing",
  "ready",
  "dispatched",
  "cancelled",
];

export function OrdersView({ lang, t, orders, onCancelOrder }: OrdersViewProps) {
  const [filter, setFilter] = useState<OrderStatus | "all">("all");
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const statusLabel = (s: OrderStatus | "all") => {
    switch (s) {
      case "all":
        return t.filterAll;
      case "pending":
        return t.statusPending;
      case "packing":
        return t.statusPacking;
      case "ready":
        return t.statusReady;
      case "dispatched":
        return t.statusDispatched;
      case "cancelled":
        return t.statusCancelled;
    }
  };

  const statusStyle = (s: OrderStatus) => {
    switch (s) {
      case "pending":
        return "bg-kisan-warning-container text-kisan-on-warning-container border-kisan-warning/25";
      case "packing":
        return "bg-kisan-info-container text-kisan-on-info-container border-kisan-info/25";
      case "ready":
        return "bg-kisan-success-container text-kisan-success border-kisan-success/25";
      case "dispatched":
        return "bg-kisan-surface-mid text-kisan-on-surface-variant border-kisan-outline-variant";
      case "cancelled":
        return "bg-kisan-error-container text-kisan-on-error-container border-kisan-error/25";
    }
  };

  const filtered = filter === "all" ? orders : orders.filter((o) => o.status === filter);

  const handleConfirmCancel = async (orderId: string) => {
    setBusyId(orderId);
    try {
      await onCancelOrder(
        orderId,
        lang === "te" ? "యజమాని రద్దు చేశారు" : "Cancelled by shop owner"
      );
      setConfirmingId(null);
    } finally {
      setBusyId(null);
    }
  };

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <ClipboardList className="h-5 w-5 text-kisan-primary" aria-hidden="true" />
          <h2 className="text-xl font-bold text-kisan-on-surface">{t.ordersTitle}</h2>
        </div>
        <span className="rounded-full bg-kisan-primary-tint px-3.5 py-1 font-mono text-sm font-bold tabular-nums text-kisan-primary">
          {filtered.length}
        </span>
      </div>

      {/* Status filter pills */}
      <div className="flex flex-wrap gap-2">
        {STATUS_FILTERS.map((s) => (
          <button
            key={s}
            type="button"
            onClick={() => setFilter(s)}
            className={`min-h-[44px] rounded-full px-4 text-sm font-semibold transition-colors duration-150 ${
              filter === s
                ? "bg-kisan-primary text-white"
                : "border border-kisan-outline-variant bg-kisan-surface-lowest text-kisan-on-surface-variant hover:bg-kisan-primary-tint"
            }`}
          >
            {statusLabel(s)}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-kisan-outline-variant bg-kisan-surface-lowest p-8 text-center text-base text-kisan-on-surface-variant">
          {t.noOrders}
        </div>
      ) : (
        <div className="space-y-3">
          {filtered.map((order) => {
            const canCancel =
              order.status === "pending" ||
              order.status === "packing" ||
              order.status === "ready";

            return (
              <article
                key={order.id}
                className="rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-4"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-base font-bold text-kisan-on-surface">{order.customer_name}</h3>
                    <p className="font-mono text-xs tabular-nums text-kisan-on-surface-variant">
                      {order.id} • {order.order_type === "wholesale" ? t.wholesale : t.retail}
                    </p>
                  </div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    {order.is_demo_data && (
                      <span className="rounded-full bg-kisan-warning-container px-2.5 py-1 text-xs font-bold text-kisan-on-warning-container">
                        DEMO
                      </span>
                    )}
                    <span
                      className={`rounded-full border px-3 py-1 text-xs font-bold ${statusStyle(
                        order.status
                      )}`}
                    >
                      {statusLabel(order.status)}
                    </span>
                  </div>
                </div>

                <ul className="mt-3 space-y-1.5">
                  {order.items.map((line, idx) => (
                    <li
                      key={`${order.id}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl bg-kisan-surface-low px-3.5 py-2.5 text-sm"
                    >
                      <span className="font-semibold text-kisan-on-surface">{line.item_name}</span>
                      <span className="font-mono font-bold tabular-nums text-kisan-primary">
                        {line.quantity} {line.unit}
                        {line.packing_summary ? ` • ${line.packing_summary}` : ""}
                      </span>
                    </li>
                  ))}
                </ul>

                {order.transcript_te && (
                  <p className="mt-2.5 rounded-xl bg-kisan-primary-tint px-3.5 py-2 text-xs font-medium text-kisan-primary">
                    &ldquo;{order.transcript_te}&rdquo;
                  </p>
                )}

                <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-kisan-surface-mid pt-3">
                  <span className="font-mono text-sm font-bold tabular-nums text-kisan-on-surface">
                    {order.total_inr !== null ? `₹${order.total_inr.toFixed(0)}` : t.priceUnset}
                  </span>

                  {canCancel && confirmingId !== order.id && (
                    <button
                      type="button"
                      onClick={() => setConfirmingId(order.id)}
                      className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl border border-kisan-error/30 bg-kisan-surface-lowest px-3.5 text-sm font-bold text-kisan-error hover:bg-kisan-error-container"
                    >
                      <Ban className="h-4 w-4" aria-hidden="true" />
                      {t.cancelOrderBtn}
                    </button>
                  )}

                  {confirmingId === order.id && (
                    <div className="flex w-full flex-wrap items-center justify-between gap-2 rounded-xl border border-kisan-error/30 bg-kisan-error-container p-3">
                      <p className="text-xs font-bold text-kisan-on-error-container">
                        {t.confirmCancelPrompt}
                      </p>
                      <div className="flex gap-2">
                        <button
                          type="button"
                          onClick={() => setConfirmingId(null)}
                          className="min-h-[44px] rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3.5 text-xs font-bold text-kisan-on-surface"
                        >
                          {t.closeBtn}
                        </button>
                        <button
                          type="button"
                          disabled={busyId === order.id}
                          onClick={() => handleConfirmCancel(order.id)}
                          className="inline-flex min-h-[44px] items-center gap-1 rounded-xl bg-kisan-error px-3.5 text-xs font-bold text-white hover:opacity-95 disabled:opacity-50"
                        >
                          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                          {t.confirmCancelYes}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}
