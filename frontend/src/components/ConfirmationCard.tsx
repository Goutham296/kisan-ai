import { useMemo, useRef, useState } from "react";
import { AlertTriangle, CheckCircle2, Plus, Trash2, Volume2, X } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type {
  InventoryItem,
  OrderCreatePayload,
  OrderLineItem,
  OrderSource,
  OrderType,
  VoiceParseResponse,
} from "../types";

interface ConfirmationCardProps {
  proposalId: string;
  lang: Lang;
  t: TranslationKeys;
  proposal: VoiceParseResponse;
  source: OrderSource;
  receivedAtMs: number;
  inventory: InventoryItem[];
  onConfirmOrder: (payload: OrderCreatePayload) => Promise<void>;
  onConfirmRestock: (sku: string, deltaQty: number, clientRequestId: string) => Promise<void>;
  onCancel: () => void;
}

interface EditableLine {
  id: string;
  sku: string;
  quantity: string;
  packMode: string;
}

function defaultPackModeForItem(item: InventoryItem | undefined, qty: number): string {
  if (!item) return "";
  if (item.unit.toLowerCase() === "kg" && item.supported_pack_sizes_g.length > 0) {
    const totalG = Math.round(qty * 1000);
    for (const g of [...item.supported_pack_sizes_g].sort((a, b) => b - a)) {
      if (totalG > 0 && totalG % g === 0) return String(g);
    }
    if (item.supports_bulk) return "bulk";
    return String(item.supported_pack_sizes_g[0]);
  }
  return "unit";
}

export function ConfirmationCard({
  proposalId,
  lang,
  t,
  proposal,
  source,
  receivedAtMs,
  inventory,
  onConfirmOrder,
  onConfirmRestock,
  onCancel,
}: ConfirmationCardProps) {
  const activeInventory = useMemo(() => inventory.filter((i) => i.is_active), [inventory]);
  const activeBySku = useMemo(
    () => new Map(activeInventory.map((i) => [i.sku, i])),
    [activeInventory]
  );
  const { parsed } = proposal;

  // Stable idempotency key per proposal (reset automatically when component remounts via key={proposalId})
  const requestKeyRef = useRef<string>(`confirm-${proposalId}`);

  const isSupportedMutation =
    parsed.intent === "create_order" || parsed.intent === "add_stock";

  const [customerName, setCustomerName] = useState(parsed.customer_name ?? "");
  const [orderType, setOrderType] = useState<OrderType>(parsed.order_type ?? "retail");
  const [notes, setNotes] = useState(parsed.notes ?? "");
  const [lines, setLines] = useState<EditableLine[]>(() =>
    parsed.items.map((item, idx) => {
      const matched = activeBySku.get(item.sku);
      // C3: NEVER preselect a fallback SKU for an UNKNOWN / unsupported product!
      const initialSku = matched ? matched.sku : "";
      const initialPack = item.is_bulk
        ? "bulk"
        : item.pack_size_g && matched?.supported_pack_sizes_g.includes(item.pack_size_g)
        ? String(item.pack_size_g)
        : defaultPackModeForItem(matched, item.quantity);
      return {
        id: `line-${idx}-${proposalId}`,
        sku: initialSku,
        quantity: String(item.quantity),
        packMode: initialPack,
      };
    })
  );
  const [submitting, setSubmitting] = useState(false);

  const lineValidation = useMemo(() => {
    const qtyBySku = new Map<string, number>();
    const results = lines.map((line) => {
      const inv = activeBySku.get(line.sku);
      const qty = Number(line.quantity);
      if (!inv) {
        return {
          valid: false,
          inv: undefined,
          qty: 0,
          summary: lang === "te" ? "వస్తువు ఎంచుకోండి" : "Select a valid product",
          error: lang === "te" ? "సరైన వస్తువు ఎంచుకోండి" : "Select a supported product",
        };
      }
      if (!Number.isFinite(qty) || qty < 0.01 || qty > 100000) {
        return {
          valid: false,
          inv,
          qty: 0,
          summary: "",
          error: lang === "te" ? "సరైన పరిమాణం నమోదు చేయండి" : "Enter a valid positive quantity",
        };
      }
      qtyBySku.set(inv.sku, (qtyBySku.get(inv.sku) ?? 0) + qty);

      const isBulk = line.packMode === "bulk" && inv.supports_bulk;
      if (isBulk) {
        return {
          valid: true,
          inv,
          qty,
          summary: lang === "te" ? `బల్క్ ${qty} ${inv.unit}` : `Bulk ${qty} ${inv.unit}`,
          error: null,
        };
      }
      if (inv.unit.toLowerCase() === "kg" && inv.supported_pack_sizes_g.length > 0) {
        const packG = Number(line.packMode);
        const totalG = Math.round(qty * 1000);
        if (!inv.supported_pack_sizes_g.includes(packG) || totalG % packG !== 0) {
          return {
            valid: false,
            inv,
            qty,
            summary: "",
            error:
              lang === "te"
                ? "ఎంచుకున్న ప్యాకెట్ పరిమాణానికి సరిపోలడం లేదు"
                : "Quantity is not evenly divisible by selected pack size",
          };
        }
        const count = totalG / packG;
        const label = packG === 1000 ? "1 kg" : `${packG} g`;
        return {
          valid: true,
          inv,
          qty,
          summary:
            lang === "te"
              ? `${count} × ${label} ప్యాకెట్లు`
              : `${count} × ${label} pack${count !== 1 ? "s" : ""}`,
          error: null,
        };
      }
      if (inv.unit.toLowerCase() === "packet" && Math.abs(qty - Math.round(qty)) > 1e-6) {
        return {
          valid: false,
          inv,
          qty,
          summary: "",
          error:
            lang === "te"
              ? "ప్యాకెట్ల సంఖ్య పూర్ణ సంఖ్యగా ఉండాలి"
              : "Packets must be a whole number",
        };
      }
      return {
        valid: true,
        inv,
        qty,
        summary: `${qty} ${inv.unit}`,
        error: null,
      };
    });

    const stockErrors: string[] = [];
    if (parsed.intent === "create_order") {
      qtyBySku.forEach((totalQty, sku) => {
        const inv = activeBySku.get(sku);
        if (inv && totalQty > inv.stock_qty) {
          stockErrors.push(
            lang === "te"
              ? `${inv.name_te || inv.name_en}: ${inv.stock_qty} ${inv.unit} మాత్రమే అందుబాటులో ఉంది`
              : `${inv.name_en}: only ${inv.stock_qty} ${inv.unit} in stock`
          );
        }
      });
    }

    const allValid =
      lines.length > 0 && results.every((r) => r.valid) && stockErrors.length === 0;
    return { results, stockErrors, allValid };
  }, [lines, activeBySku, lang, parsed.intent]);

  const updateLine = (id: string, patch: Partial<EditableLine>) => {
    setLines((prev) =>
      prev.map((l) => {
        if (l.id !== id) return l;
        const next = { ...l, ...patch };
        if (patch.sku !== undefined) {
          const inv = activeBySku.get(patch.sku);
          next.packMode = defaultPackModeForItem(inv, Number(next.quantity) || 1);
        }
        return next;
      })
    );
  };

  const removeLine = (id: string) => {
    setLines((prev) => prev.filter((l) => l.id !== id));
  };

  const addLine = () => {
    setLines((prev) => [
      ...prev,
      {
        id: `line-add-${Date.now()}`,
        sku: "",
        quantity: "1",
        packMode: "",
      },
    ]);
  };

  const speakSummary = () => {
    if (typeof window === "undefined" || !("speechSynthesis" in window)) return;
    const textToSpeak =
      lang === "te"
        ? parsed.clarification_question_te || parsed.confirmation_te
        : parsed.confirmation_en;
    const utterance = new SpeechSynthesisUtterance(textToSpeak);
    utterance.lang = lang === "te" ? "te-IN" : "en-IN";
    window.speechSynthesis.cancel();
    window.speechSynthesis.speak(utterance);
  };

  const handleConfirm = async () => {
    if (!isSupportedMutation || !lineValidation.allValid || submitting) return;
    setSubmitting(true);
    try {
      if (parsed.intent === "add_stock") {
        // C2 + N1: Restock every line with a deterministic per-line idempotency key
        for (let i = 0; i < lines.length; i++) {
          const r = lineValidation.results[i];
          if (r.inv && r.qty > 0) {
            await onConfirmRestock(r.inv.sku, r.qty, `${requestKeyRef.current}-restock-${i}`);
          }
        }
        return;
      }

      const orderItems: OrderLineItem[] = lines.map((line, i) => {
        const inv = lineValidation.results[i].inv!;
        const isBulk = line.packMode === "bulk" && inv.supports_bulk;
        const packSizeG =
          !isBulk && inv.supported_pack_sizes_g.length > 0 ? Number(line.packMode) : null;
        return {
          sku: inv.sku,
          item_name: inv.name_en,
          quantity: lineValidation.results[i].qty,
          unit: inv.unit,
          pack_size_g: packSizeG,
          is_bulk: isBulk,
        };
      });

      // H8: Track edits including customer_name, order_type, notes, and items
      const editedFields: string[] = [];
      if ((parsed.customer_name ?? "").trim() !== customerName.trim()) {
        editedFields.push("customer_name");
      }
      if ((parsed.order_type ?? "retail") !== orderType) {
        editedFields.push("order_type");
      }
      if ((parsed.notes ?? "").trim() !== notes.trim()) {
        editedFields.push("notes");
      }
      const originalSig = JSON.stringify(
        parsed.items.map((i) => [i.sku, i.quantity, i.pack_size_g ?? null, Boolean(i.is_bulk)])
      );
      const currentSig = JSON.stringify(
        orderItems.map((i) => [i.sku, i.quantity, i.pack_size_g ?? null, Boolean(i.is_bulk)])
      );
      if (originalSig !== currentSig) {
        editedFields.push("items");
      }

      await onConfirmOrder({
        customer_name:
          customerName.trim() || (lang === "te" ? "సాధారణ కస్టమర్" : "Walk-in Customer"),
        order_type: orderType,
        items: orderItems,
        notes: notes.trim() || null,
        transcript_te: parsed.transcript_te,
        source,
        client_request_id: requestKeyRef.current,
        was_edited: editedFields.length > 0,
        edited_fields: editedFields,
        parse_latency_ms: proposal.parse_latency_ms,
        time_to_confirm_ms: Math.max(0, Date.now() - receivedAtMs),
      });
    } finally {
      setSubmitting(false);
    }
  };

  // C3: Non-order / unsupported intents (unknown, update_order_status) show clear notice, NEVER a Confirm Order button
  if (!isSupportedMutation) {
    return (
      <section className="rounded-2xl border-2 border-kisan-warning bg-kisan-surface-lowest p-5 shadow-sm">
        <div className="flex items-start justify-between gap-2">
          <h2 className="text-lg font-bold text-kisan-on-surface">{t.clarificationLabel}</h2>
          <button
            type="button"
            onClick={onCancel}
            aria-label={t.closeBtn}
            className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-kisan-outline-variant text-kisan-on-surface-variant"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        <p className="mt-3 rounded-xl bg-kisan-warning-container p-3.5 text-base font-bold text-kisan-on-warning-container">
          {parsed.clarification_question_te ||
            (lang === "te"
              ? "ఈ ఆదేశం స్పష్టంగా లేదు లేదా ఈ చర్యకు మద్దతు లేదు. దయచేసి మళ్ళీ స్పష్టంగా చెప్పండి."
              : "This instruction is unclear or not supported via voice. Please clarify or use the screen controls.")}
        </p>
      </section>
    );
  }

  return (
    <section className="rounded-2xl border-2 border-kisan-primary bg-kisan-surface-lowest p-5 shadow-sm">
      <div className="flex items-start justify-between gap-2">
        <h2 className="text-lg font-bold text-kisan-on-surface">{t.confirmTitle}</h2>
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
            onClick={onCancel}
            aria-label={t.cancelBtn}
            className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-kisan-outline-variant text-kisan-on-surface-variant hover:bg-kisan-surface-low"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
      </div>

      <div className="mt-3 rounded-xl bg-kisan-primary-tint p-3.5">
        <p className="text-base font-bold text-kisan-primary">
          {lang === "te" ? parsed.confirmation_te : parsed.confirmation_en}
        </p>
        {parsed.needs_clarification && parsed.clarification_question_te && (
          <p className="mt-2 rounded-lg bg-kisan-warning-container px-3 py-2 text-xs font-bold text-kisan-on-warning-container">
            {t.clarificationLabel}: {parsed.clarification_question_te}
          </p>
        )}
      </div>

      {(proposal.unsupported_items.length > 0 || lineValidation.stockErrors.length > 0) && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-xl border border-kisan-warning/30 bg-kisan-warning-container p-3 text-xs font-semibold text-kisan-on-warning-container"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-kisan-warning" aria-hidden="true" />
          <div>
            {proposal.unsupported_items.length > 0 && (
              <p>
                {lang === "te"
                  ? `మా జాబితాలో లేని వస్తువులు: ${proposal.unsupported_items.join(", ")}`
                  : `Unsupported items (select a valid product or remove): ${proposal.unsupported_items.join(", ")}`}
              </p>
            )}
            {lineValidation.stockErrors.map((err) => (
              <p key={err}>{err}</p>
            ))}
          </div>
        </div>
      )}

      {parsed.intent !== "add_stock" && (
        <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
          <div>
            <label className="block text-xs font-bold text-slate-700">{t.customerLabel}</label>
            <input
              type="text"
              value={customerName}
              onChange={(e) => setCustomerName(e.target.value)}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700">
              {t.retail} / {t.wholesale}
            </label>
            <select
              value={orderType}
              onChange={(e) => setOrderType(e.target.value as OrderType)}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
            >
              <option value="retail">{t.retail}</option>
              <option value="wholesale">{t.wholesale}</option>
            </select>
          </div>
        </div>
      )}

      {/* C2: Render EVERY parsed line item — editable and removable */}
      <div className="mt-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold uppercase text-slate-600">
            {t.productLabel} ({lines.length})
          </span>
          <button
            type="button"
            onClick={addLine}
            className="inline-flex min-h-[40px] items-center gap-1 rounded-xl border border-teal-200 px-3 text-xs font-bold text-teal-800 hover:bg-teal-50"
          >
            <Plus className="h-3.5 w-3.5" />
            {lang === "te" ? "మరో వస్తువు" : "Add Line"}
          </button>
        </div>

        {lines.map((line, idx) => {
          const val = lineValidation.results[idx];
          const inv = val?.inv;
          return (
            <div
              key={line.id}
              className="grid grid-cols-1 gap-2.5 rounded-xl border border-slate-200 bg-slate-50 p-3 sm:grid-cols-12"
            >
              <div className="sm:col-span-5">
                <select
                  aria-label={`${t.productLabel} ${idx + 1}`}
                  value={line.sku}
                  onChange={(e) => updateLine(line.id, { sku: e.target.value })}
                  className="min-h-[48px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
                >
                  <option value="">
                    {lang === "te" ? "-- వస్తువు ఎంచుకోండి --" : "-- Select product --"}
                  </option>
                  {activeInventory.map((i) => (
                    <option key={i.sku} value={i.sku}>
                      {lang === "te" ? i.name_te || i.name_en : i.name_en}
                    </option>
                  ))}
                </select>
              </div>

              <div className="sm:col-span-3">
                <input
                  type="number"
                  aria-label={`${t.quantityLabel} ${idx + 1}`}
                  min={inv?.unit === "kg" ? "0.25" : "1"}
                  step={inv?.unit === "kg" ? "0.25" : "1"}
                  value={line.quantity}
                  onChange={(e) => updateLine(line.id, { quantity: e.target.value })}
                  className="min-h-[48px] w-full rounded-xl border border-slate-300 bg-white px-3 text-sm"
                />
              </div>

              <div className="sm:col-span-3">
                {inv && inv.supported_pack_sizes_g.length > 0 ? (
                  <select
                    aria-label={`${t.packingLabel} ${idx + 1}`}
                    value={line.packMode}
                    onChange={(e) => updateLine(line.id, { packMode: e.target.value })}
                    className="min-h-[48px] w-full rounded-xl border border-slate-300 bg-white px-2.5 text-sm"
                  >
                    {inv.supported_pack_sizes_g.map((g) => (
                      <option key={g} value={String(g)}>
                        {g === 1000 ? "1 kg" : `${g} g`}
                      </option>
                    ))}
                    {inv.supports_bulk && <option value="bulk">{t.bulkOption}</option>}
                  </select>
                ) : (
                  <div className="flex min-h-[48px] items-center rounded-xl border border-slate-200 bg-slate-100 px-3 text-xs font-semibold text-slate-600">
                    {inv ? inv.unit : "—"}
                  </div>
                )}
              </div>

              <div className="flex items-center justify-end sm:col-span-1">
                <button
                  type="button"
                  onClick={() => removeLine(line.id)}
                  aria-label={lang === "te" ? "తొలగించు" : "Remove line"}
                  className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl border border-rose-200 bg-white text-rose-700 hover:bg-rose-50"
                >
                  <Trash2 className="h-4 w-4" />
                </button>
              </div>

              <div className="sm:col-span-12 text-xs">
                {val?.error ? (
                  <span className="font-bold text-rose-700">{val.error}</span>
                ) : (
                  <span className="font-bold text-teal-800">{val?.summary}</span>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {parsed.intent !== "add_stock" && (
        <div className="mt-3">
          <label className="block text-xs font-bold text-slate-700">{t.notesLabel}</label>
          <input
            type="text"
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
          />
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center justify-end gap-2.5 border-t border-kisan-surface-mid pt-4">
        <button
          type="button"
          onClick={onCancel}
          className="min-h-[48px] rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-5 text-sm font-bold text-kisan-on-surface hover:bg-kisan-surface-low"
        >
          {t.cancelBtn}
        </button>
        <button
          type="button"
          disabled={submitting || !lineValidation.allValid}
          onClick={handleConfirm}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-xl bg-kisan-primary px-6 text-base font-bold text-white hover:bg-kisan-primary-container disabled:opacity-50"
        >
          <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
          {submitting ? t.saving : t.confirmBtn}
        </button>
      </div>
    </section>
  );
}
