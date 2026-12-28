import { Boxes, Volume2, X } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type { InventoryItem, VoiceParseResponse } from "../types";

interface StockEnquiryCardProps {
  lang: Lang;
  t: TranslationKeys;
  response: VoiceParseResponse;
  onClose: () => void;
}

/** Deterministic stock summary built strictly from verified DB items (N2 — never trusts model numbers). */
export function buildVerifiedStockSummary(items: InventoryItem[], lang: Lang): string {
  if (items.length === 0) {
    return lang === "te"
      ? "ఈ వస్తువు మా షాపు జాబితాలో అందుబాటులో లేదు."
      : "No matching products found in the active shop catalog.";
  }
  if (lang === "te") {
    return items
      .map((i) => `${i.name_te || i.name_en} ${i.stock_qty} ${i.unit} ఉంది`)
      .join(". ");
  }
  return items.map((i) => `${i.name_en}: ${i.stock_qty} ${i.unit} available`).join(". ");
}

export function StockEnquiryCard({ lang, t, response, onClose }: StockEnquiryCardProps) {
  const verifiedSummary = buildVerifiedStockSummary(response.stock_enquiry_items, lang);
  const verifiedTeluguSpeech = buildVerifiedStockSummary(response.stock_enquiry_items, "te");

  const speakSummary = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const utterance = new SpeechSynthesisUtterance(verifiedTeluguSpeech);
    utterance.lang = "te-IN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  };

  return (
    <section className="rounded-2xl border-2 border-kisan-primary bg-kisan-surface-lowest p-5 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <Boxes className="h-5 w-5 text-kisan-primary" aria-hidden="true" />
          <h2 className="text-lg font-bold text-kisan-on-surface">{t.stockEnquiryTitle}</h2>
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={speakSummary}
            aria-label={t.readAloud}
            className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-kisan-secondary-container bg-kisan-primary-tint text-kisan-primary hover:bg-kisan-secondary-container"
          >
            <Volume2 className="h-5 w-5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={onClose}
            aria-label={t.closeBtn}
            className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-kisan-outline-variant text-kisan-on-surface-variant hover:bg-kisan-surface-low"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {/* Deterministic DB-verified summary only (N2) */}
      <p className="mt-3 rounded-xl bg-kisan-primary-tint p-3.5 text-base font-bold text-kisan-primary">
        {verifiedSummary}
      </p>

      {response.unsupported_items.length > 0 && (
        <p className="mt-2 rounded-xl bg-kisan-warning-container px-3.5 py-2 text-xs font-bold text-kisan-on-warning-container">
          {lang === "te"
            ? `ఈ వస్తువులు మా జాబితాలో లేవు: ${response.unsupported_items.join(", ")}`
            : `Not in active catalog: ${response.unsupported_items.join(", ")}`}
        </p>
      )}

      <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
        {response.stock_enquiry_items.map((item) => {
          const isLow = item.stock_qty <= item.low_stock_threshold;
          return (
            <div
              key={item.sku}
              className="flex items-center justify-between rounded-xl border border-kisan-outline-variant bg-kisan-surface-low px-3.5 py-3"
            >
              <div>
                <p className="text-sm font-bold text-kisan-on-surface">
                  {lang === "te" ? item.name_te || item.name_en : item.name_en}
                </p>
                <p className="text-xs text-kisan-on-surface-variant">
                  {lang === "te" ? item.name_en : item.name_te}
                </p>
              </div>
              <div className="text-right">
                <p className="font-mono text-base font-bold tabular-nums text-kisan-primary">
                  {item.stock_qty} {item.unit}
                </p>
                {isLow && (
                  <span className="inline-block rounded-full bg-kisan-warning-container px-2 py-0.5 text-[11px] font-bold text-kisan-on-warning-container">
                    {t.lowStockBadge}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
