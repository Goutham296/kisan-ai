import { useEffect, useMemo, useRef, useState } from "react";
import { ClipboardPlus, Loader2, Mic, Send, Square } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type { InventoryItem, OrderCreatePayload, OrderType } from "../types";

interface VoiceRecorderProps {
  lang: Lang;
  t: TranslationKeys;
  inventory: InventoryItem[];
  geminiConfigured: boolean;
  isParsing: boolean;
  onAudioCaptured: (blob: Blob, mimeType: string) => Promise<void>;
  onTextSubmitted: (text: string) => Promise<void>;
  onManualOrder: (payload: OrderCreatePayload) => Promise<void>;
}

const SAMPLE_PROMPTS_TE = [
  "రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.",
  "సాధారణ టీ పొడి 10 కేజీ బల్క్ హోల్‌సేల్ ఆర్డర్",
  "లమ్సా టీ పొడి ఎంత స్టాక్ ఉంది?",
];

const SAMPLE_PROMPTS_EN = [
  "2 kg Lamsa Mix Tea Powder in 500 g packs for Ramesh Shop",
  "10 kg Regular Tea Powder bulk wholesale order",
  "Check stock for Lamsa Mix Tea Powder",
];

function pickSupportedMimeType(): string {
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/mp4",
    "audio/ogg;codecs=opus",
  ];
  if (typeof MediaRecorder === "undefined") return "audio/webm";
  for (const type of candidates) {
    if (MediaRecorder.isTypeSupported(type)) return type;
  }
  return "audio/webm";
}

export function VoiceRecorder({
  lang,
  t,
  inventory,
  geminiConfigured,
  isParsing,
  onAudioCaptured,
  onTextSubmitted,
  onManualOrder,
}: VoiceRecorderProps) {
  const activeInventory = useMemo(() => inventory.filter((i) => i.is_active), [inventory]);

  const [isRecording, setIsRecording] = useState(false);
  const [seconds, setSeconds] = useState(0);
  const [micError, setMicError] = useState<string | null>(null);
  const [textInput, setTextInput] = useState("");
  const [showManual, setShowManual] = useState(false);

  const [manualCustomer, setManualCustomer] = useState("");
  const [manualOrderType, setManualOrderType] = useState<OrderType>("retail");
  const [manualSku, setManualSku] = useState("");
  const [manualQty, setManualQty] = useState("2");
  const [manualPackMode, setManualPackMode] = useState<string>("500");
  const [manualNotes, setManualNotes] = useState("");
  const [manualBusy, setManualBusy] = useState(false);

  const selectedManualItem = useMemo(() => {
    const skuToUse = manualSku || activeInventory[0]?.sku || "";
    return activeInventory.find((i) => i.sku === skuToUse) ?? activeInventory[0];
  }, [activeInventory, manualSku]);

  useEffect(() => {
    if (!selectedManualItem) return;
    if (selectedManualItem.supported_pack_sizes_g.length > 0) {
      if (
        manualPackMode !== "bulk" &&
        !selectedManualItem.supported_pack_sizes_g.includes(Number(manualPackMode))
      ) {
        setManualPackMode(String(selectedManualItem.supported_pack_sizes_g[0]));
      }
    } else {
      setManualPackMode("unit");
    }
  }, [selectedManualItem, manualPackMode]);

  const recorderRef = useRef<MediaRecorder | null>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const startingMicRef = useRef(false);
  const unmountedRef = useRef(false);
  const chunksRef = useRef<BlobPart[]>([]);
  const timerRef = useRef<number | null>(null);
  const manualRequestIdRef = useRef<string>(
    `manual-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
  );

  // N3: Always stop active MediaRecorder and release microphone tracks on unmount
  useEffect(() => {
    unmountedRef.current = false;
    return () => {
      unmountedRef.current = true;
      if (timerRef.current) window.clearInterval(timerRef.current);
      if (recorderRef.current && recorderRef.current.state !== "inactive") {
        recorderRef.current.onstop = null;
        recorderRef.current.stop();
      }
      if (streamRef.current) {
        streamRef.current.getTracks().forEach((tr) => tr.stop());
        streamRef.current = null;
      }
    };
  }, []);

  const startRecording = async () => {
    // N6: Prevent double-tap while microphone permission prompt is pending
    if (startingMicRef.current || isRecording) return;
    setMicError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setMicError(
        lang === "te"
          ? "ఈ బ్రౌజర్‌లో మైక్రోఫోన్ అందుబాటులో లేదు. కింద టైప్ చేయండి లేదా చేతితో ఆర్డర్ రాయండి."
          : "Microphone is unavailable in this browser. Use text or manual entry below."
      );
      return;
    }
    startingMicRef.current = true;
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      if (unmountedRef.current) {
        stream.getTracks().forEach((tr) => tr.stop());
        return;
      }
      streamRef.current = stream;
      const mimeType = pickSupportedMimeType();
      const recorder = new MediaRecorder(stream, { mimeType });
      chunksRef.current = [];

      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) chunksRef.current.push(ev.data);
      };

      recorder.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        streamRef.current = null;
        if (timerRef.current) window.clearInterval(timerRef.current);
        if (unmountedRef.current) return;
        setIsRecording(false);
        const blob = new Blob(chunksRef.current, { type: mimeType });
        if (blob.size > 0) {
          await onAudioCaptured(blob, mimeType);
        }
      };

      recorderRef.current = recorder;
      recorder.start();
      setSeconds(0);
      setIsRecording(true);
      timerRef.current = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    } catch {
      setMicError(
        lang === "te"
          ? "మైక్రోఫోన్ అనుమతి ఇవ్వలేదు. దయచేసి అనుమతి ఇవ్వండి లేదా చేతితో ఆర్డర్ రాయండి."
          : "Microphone permission denied. Please allow access or use text/manual mode."
      );
    } finally {
      startingMicRef.current = false;
    }
  };

  const stopRecording = () => {
    if (recorderRef.current && recorderRef.current.state !== "inactive") {
      recorderRef.current.stop();
    }
  };

  const handleTextSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!textInput.trim() || isParsing) return;
    await onTextSubmitted(textInput.trim());
    setTextInput("");
  };

  const handleManualSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const item = selectedManualItem;
    const qty = Number(manualQty);
    if (!manualCustomer.trim() || !item || !(qty > 0)) return;
    setManualBusy(true);
    try {
      const isBulk = manualPackMode === "bulk";
      const packSizeG =
        !isBulk && item.supported_pack_sizes_g.length > 0 ? Number(manualPackMode) : null;

      await onManualOrder({
        customer_name: manualCustomer.trim(),
        order_type: manualOrderType,
        items: [
          {
            sku: item.sku,
            item_name: item.name_en,
            quantity: qty,
            unit: item.unit,
            pack_size_g: packSizeG,
            is_bulk: isBulk,
          },
        ],
        notes: manualNotes.trim() || null,
        source: "manual",
        client_request_id: manualRequestIdRef.current,
        was_edited: false,
        edited_fields: [],
      });
      // Rotate manual idempotency key ONLY after a confirmed save (M2)
      manualRequestIdRef.current = `manual-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
      setManualCustomer("");
      setManualQty("2");
      setManualNotes("");
      setShowManual(false);
    } finally {
      setManualBusy(false);
    }
  };

  const samplePrompts = lang === "te" ? SAMPLE_PROMPTS_TE : SAMPLE_PROMPTS_EN;

  return (
    <section className="rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-xl font-bold text-kisan-on-surface">{t.speakTitle}</h2>
        <button
          type="button"
          onClick={() => setShowManual((v) => !v)}
          className="inline-flex min-h-[48px] items-center gap-2 rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-4 text-sm font-bold text-kisan-primary hover:bg-kisan-primary-tint"
        >
          <ClipboardPlus className="h-4 w-4" aria-hidden="true" />
          {showManual ? t.hideManualBtn : t.manualBtn}
        </button>
      </div>

      {/* Prominent Stitch Focal Voice Button (96×96px touch target) */}
      <div className="mt-4 flex flex-col items-center justify-center rounded-2xl border border-kisan-secondary-container bg-kisan-primary-tint px-4 py-7 text-center">
        <button
          type="button"
          disabled={isParsing}
          onClick={isRecording ? stopRecording : startRecording}
          className={`flex h-24 w-24 items-center justify-center rounded-full shadow-md transition-transform duration-150 active:scale-95 disabled:opacity-60 ${
            isRecording
              ? "mic-recording-ring bg-kisan-error text-white"
              : "bg-kisan-primary text-white hover:bg-kisan-primary-container"
          }`}
          aria-label={isRecording ? t.listening : t.tapToSpeak}
        >
          {isParsing ? (
            <Loader2 className="h-10 w-10 animate-spin" aria-hidden="true" />
          ) : isRecording ? (
            <Square className="h-8 w-8 fill-current" aria-hidden="true" />
          ) : (
            <Mic className="h-10 w-10" aria-hidden="true" />
          )}
        </button>

        <p className="mt-4 text-lg font-bold text-kisan-on-surface">
          {isParsing
            ? t.understanding
            : isRecording
            ? `${t.listening} (0:${String(seconds).padStart(2, "0")})`
            : t.tapToSpeak}
        </p>
        <p className="mt-1 max-w-md text-sm text-kisan-on-surface-variant">{t.voiceHint}</p>

        {!geminiConfigured && (
          <p className="mt-3 rounded-xl border border-kisan-warning/30 bg-kisan-warning-container px-4 py-2 text-xs font-semibold text-kisan-on-warning-container">
            {t.voiceUnavailableNotice}
          </p>
        )}
        {micError && (
          <p role="alert" className="mt-2 rounded-xl bg-kisan-error-container px-3.5 py-2 text-xs font-bold text-kisan-on-error-container">
            {micError}
          </p>
        )}
      </div>

      {/* Text input */}
      <form onSubmit={handleTextSubmit} className="mt-4 flex flex-col gap-2 sm:flex-row">
        <input
          type="text"
          value={textInput}
          onChange={(e) => setTextInput(e.target.value)}
          placeholder={t.textPlaceholder}
          aria-label={t.textPlaceholder}
          className="min-h-[48px] flex-1 rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-4 text-base text-kisan-on-surface focus:border-kisan-primary"
        />
        <button
          type="submit"
          disabled={isParsing || !textInput.trim()}
          className="inline-flex min-h-[48px] items-center justify-center gap-2 rounded-xl bg-kisan-primary px-5 text-sm font-bold text-white hover:bg-kisan-primary-container disabled:opacity-50"
        >
          <Send className="h-4 w-4" aria-hidden="true" />
          {t.parseBtn}
        </button>
      </form>

      {/* Sample Telugu / English chips */}
      <div className="mt-3 flex flex-wrap gap-2">
        {samplePrompts.map((sample) => (
          <button
            key={sample}
            type="button"
            disabled={isParsing}
            onClick={() => setTextInput(sample)}
            className="min-h-[44px] rounded-full border border-kisan-outline-variant bg-kisan-surface-low px-3.5 py-2 text-left text-xs font-semibold text-kisan-on-surface hover:border-kisan-primary hover:bg-kisan-primary-tint"
          >
            {sample}
          </button>
        ))}
      </div>

      {/* Manual Order Fallback */}
      {showManual && selectedManualItem && (
        <form
          onSubmit={handleManualSubmit}
          className="mt-5 grid grid-cols-1 gap-3.5 rounded-2xl border border-kisan-outline-variant bg-kisan-surface-low p-4 sm:grid-cols-2"
        >
          <div className="flex flex-wrap items-center justify-between gap-2 sm:col-span-2">
            <h3 className="text-base font-bold text-kisan-on-surface">{t.manualTitle}</h3>
            <div className="flex gap-1 rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest p-1">
              {(["retail", "wholesale"] as OrderType[]).map((type) => (
                <button
                  key={type}
                  type="button"
                  onClick={() => setManualOrderType(type)}
                  className={`min-h-[44px] rounded-lg px-3.5 text-xs font-bold ${
                    manualOrderType === type
                      ? "bg-kisan-primary text-white"
                      : "text-kisan-on-surface-variant"
                  }`}
                >
                  {type === "retail" ? t.retail : t.wholesale}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-kisan-on-surface-variant">{t.customerLabel}</label>
            <input
              required
              type="text"
              value={manualCustomer}
              onChange={(e) => setManualCustomer(e.target.value)}
              placeholder={t.customerPlaceholder}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3.5 text-base"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-kisan-on-surface-variant">{t.productLabel}</label>
            <select
              value={selectedManualItem.sku}
              onChange={(e) => setManualSku(e.target.value)}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3 text-base"
            >
              {activeInventory.map((i) => (
                <option key={i.sku} value={i.sku}>
                  {lang === "te" ? `${i.name_te} (${i.stock_qty} ${i.unit})` : `${i.name_en} (${i.stock_qty} ${i.unit})`}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-bold text-kisan-on-surface-variant">
              {t.quantityLabel} ({selectedManualItem.unit})
            </label>
            <input
              required
              type="number"
              min={selectedManualItem.unit === "kg" ? "0.25" : "1"}
              step={selectedManualItem.unit === "kg" ? "0.25" : "1"}
              value={manualQty}
              onChange={(e) => setManualQty(e.target.value)}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3.5 font-mono text-base tabular-nums"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-kisan-on-surface-variant">{t.packingLabel}</label>
            {selectedManualItem.supported_pack_sizes_g.length > 0 ? (
              <select
                value={manualPackMode}
                onChange={(e) => setManualPackMode(e.target.value)}
                className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3 text-base"
              >
                {selectedManualItem.supported_pack_sizes_g.map((g) => (
                  <option key={g} value={String(g)}>
                    {g === 1000 ? "1 kg" : `${g} g`}
                  </option>
                ))}
                {selectedManualItem.supports_bulk && (
                  <option value="bulk">{t.bulkOption}</option>
                )}
              </select>
            ) : (
              <input
                disabled
                value={selectedManualItem.unit}
                className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-mid px-3.5 text-base text-kisan-on-surface-variant"
              />
            )}
          </div>

          <div className="sm:col-span-2">
            <label className="block text-xs font-bold text-kisan-on-surface-variant">{t.notesLabel}</label>
            <input
              type="text"
              value={manualNotes}
              onChange={(e) => setManualNotes(e.target.value)}
              placeholder={t.notesPlaceholder}
              className="mt-1 min-h-[48px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-3.5 text-base"
            />
          </div>

          <div className="flex justify-end sm:col-span-2">
            <button
              type="submit"
              disabled={manualBusy}
              className="min-h-[48px] w-full rounded-xl bg-kisan-primary px-6 text-base font-bold text-white hover:bg-kisan-primary-container disabled:opacity-50 sm:w-auto"
            >
              {manualBusy ? t.saving : t.saveOrderBtn}
            </button>
          </div>
        </form>
      )}
    </section>
  );
}
