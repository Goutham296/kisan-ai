import { AlertTriangle, Boxes, Plus } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type { InventoryItem } from "../types";

interface InventoryViewProps {
  lang: Lang;
  t: TranslationKeys;
  inventory: InventoryItem[];
  onQuickRestock: (sku: string, deltaQty: number) => Promise<void>;
}

export function InventoryView({ lang, t, inventory, onQuickRestock }: InventoryViewProps) {
  const activeItems = inventory.filter((i) => i.is_active);

  return (
    <section className="space-y-4">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Boxes className="h-5 w-5 text-kisan-primary" aria-hidden="true" />
          <h2 className="text-xl font-bold text-kisan-on-surface">{t.stockTitle}</h2>
        </div>
        <span className="rounded-full bg-kisan-primary-tint px-3.5 py-1 font-mono text-sm font-bold tabular-nums text-kisan-primary">
          {activeItems.length}
        </span>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {activeItems.map((item) => {
          const isLow = item.stock_qty <= item.low_stock_threshold;
          return (
            <article
              key={item.sku}
              className={`rounded-2xl border p-4 ${
                isLow
                  ? "border-kisan-warning/50 bg-kisan-warning-container/40"
                  : "border-kisan-outline-variant bg-kisan-surface-lowest"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-base font-bold text-kisan-on-surface">
                    {lang === "te" ? item.name_te || item.name_en : item.name_en}
                  </h3>
                  <p className="text-xs text-kisan-on-surface-variant">
                    {lang === "te" ? item.name_en : item.name_te}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  {item.is_demo_data && (
                    <span className="rounded-full bg-kisan-surface-mid px-2.5 py-0.5 text-[11px] font-bold text-kisan-on-surface-variant">
                      {t.demoStockBadge}
                    </span>
                  )}
                  {isLow && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-kisan-warning-container px-2.5 py-0.5 text-[11px] font-bold text-kisan-on-warning-container">
                      <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                      {t.lowStockBadge}
                    </span>
                  )}
                </div>
              </div>

              <div className="mt-3 flex flex-wrap gap-1.5 text-xs">
                {item.supported_pack_sizes_g.map((g) => (
                  <span
                    key={g}
                    className="rounded-full border border-kisan-outline-variant bg-kisan-surface-low px-2.5 py-0.5 font-mono font-medium tabular-nums text-kisan-on-surface"
                  >
                    {g === 1000 ? "1 kg" : `${g} g`}
                  </span>
                ))}
                {item.supports_bulk && (
                  <span className="rounded-full bg-kisan-primary-tint px-2.5 py-0.5 font-bold text-kisan-primary">
                    {t.bulkOption}
                  </span>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-kisan-surface-mid pt-3">
                <div>
                  <p className="font-display text-2xl font-bold tabular-nums text-kisan-on-surface">
                    {item.stock_qty}{" "}
                    <span className="font-sans text-sm font-semibold text-kisan-on-surface-variant">
                      {item.unit}
                    </span>
                  </p>
                  <p className="font-mono text-xs tabular-nums text-kisan-on-surface-variant">
                    {item.unit_price_inr !== null
                      ? `₹${item.unit_price_inr} / ${item.unit}`
                      : t.priceUnset}
                  </p>
                </div>

                <button
                  type="button"
                  onClick={() => onQuickRestock(item.sku, 5)}
                  className="inline-flex min-h-[48px] items-center gap-1 rounded-xl border-2 border-kisan-primary bg-kisan-surface-lowest px-4 text-sm font-bold text-kisan-primary transition-colors duration-150 hover:bg-kisan-primary-tint"
                >
                  <Plus className="h-4 w-4" aria-hidden="true" />
                  {t.restockPlus5}
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}
