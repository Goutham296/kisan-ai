import { ArrowRight, PackageCheck } from "lucide-react";
import type { TranslationKeys } from "../i18n/translations";
import type { OrderRecord } from "../types";

interface PackingBoardProps {
  t: TranslationKeys;
  orders: OrderRecord[];
  onAdvanceStatus: (
    orderId: string,
    nextStatus: "pending" | "packing" | "ready" | "dispatched"
  ) => Promise<void>;
}

export function PackingBoard({ t, orders, onAdvanceStatus }: PackingBoardProps) {
  const columns: {
    status: "pending" | "packing" | "ready" | "dispatched";
    label: string;
    badgeClass: string;
    nextStatus?: "packing" | "ready" | "dispatched";
    nextLabel?: string;
  }[] = [
    {
      status: "pending",
      label: t.statusPending,
      badgeClass: "bg-kisan-warning-container text-kisan-on-warning-container",
      nextStatus: "packing",
      nextLabel: t.nextStartPacking,
    },
    {
      status: "packing",
      label: t.statusPacking,
      badgeClass: "bg-kisan-info-container text-kisan-on-info-container",
      nextStatus: "ready",
      nextLabel: t.nextMarkReady,
    },
    {
      status: "ready",
      label: t.statusReady,
      badgeClass: "bg-kisan-success-container text-kisan-success",
      nextStatus: "dispatched",
      nextLabel: t.nextDispatch,
    },
    {
      status: "dispatched",
      label: t.statusDispatched,
      badgeClass: "bg-kisan-surface-mid text-kisan-on-surface-variant",
    },
  ];

  const activeOrders = orders.filter((o) => o.status !== "cancelled");

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <PackageCheck className="h-5 w-5 text-kisan-primary" aria-hidden="true" />
          <h2 className="text-xl font-bold text-kisan-on-surface">{t.packingTitle}</h2>
        </div>
        <span className="rounded-full bg-kisan-primary-tint px-3.5 py-1 font-mono text-sm font-bold tabular-nums text-kisan-primary">
          {activeOrders.length}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {columns.map((col) => {
          const colOrders = activeOrders.filter((o) => o.status === col.status);
          return (
            <div
              key={col.status}
              className="rounded-2xl border border-kisan-outline-variant bg-kisan-surface-low p-3"
            >
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-sm font-bold text-kisan-on-surface">{col.label}</h3>
                <span
                  className={`rounded-full px-2.5 py-0.5 font-mono text-xs font-bold tabular-nums ${col.badgeClass}`}
                >
                  {colOrders.length}
                </span>
              </div>

              <div className="space-y-2.5">
                {colOrders.length === 0 ? (
                  <p className="rounded-xl border border-dashed border-kisan-outline-variant bg-kisan-surface-lowest/70 p-4 text-center text-xs text-kisan-on-surface-variant">
                    {t.noOrders}
                  </p>
                ) : (
                  colOrders.map((order) => (
                    <article
                      key={order.id}
                      className="rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest p-3.5"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-base font-bold text-kisan-on-surface">
                            {order.customer_name}
                          </p>
                          <p className="font-mono text-[11px] tabular-nums text-kisan-on-surface-variant">
                            {order.id} • {order.order_type === "wholesale" ? t.wholesale : t.retail}
                          </p>
                        </div>
                        {order.is_demo_data && (
                          <span className="rounded-full bg-kisan-warning-container px-2 py-0.5 text-[10px] font-bold text-kisan-on-warning-container">
                            DEMO
                          </span>
                        )}
                      </div>

                      <ul className="mt-2.5 space-y-1.5 text-xs text-kisan-on-surface">
                        {order.items.map((line, idx) => (
                          <li
                            key={`${order.id}-${idx}`}
                            className="rounded-lg bg-kisan-surface-low px-2.5 py-2"
                          >
                            <div className="flex justify-between gap-2 font-semibold">
                              <span>{line.item_name}</span>
                              <span className="font-mono tabular-nums">
                                {line.quantity} {line.unit}
                              </span>
                            </div>
                            {line.packing_summary && (
                              <p className="mt-0.5 font-mono font-bold tabular-nums text-kisan-primary">
                                {line.packing_summary}
                              </p>
                            )}
                          </li>
                        ))}
                      </ul>

                      {col.nextStatus && col.nextLabel && (
                        <button
                          type="button"
                          onClick={() => onAdvanceStatus(order.id, col.nextStatus!)}
                          className="mt-3 flex min-h-[48px] w-full items-center justify-center gap-1.5 rounded-xl bg-kisan-primary px-3 text-sm font-bold text-white transition-colors duration-150 hover:bg-kisan-primary-container"
                        >
                          {col.nextLabel}
                          <ArrowRight className="h-4 w-4" aria-hidden="true" />
                        </button>
                      )}
                    </article>
                  ))
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
