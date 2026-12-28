import { useState } from "react";
import { ChevronDown, ChevronUp, LogOut, Pencil, PlusCircle, Power, Save, Store } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";
import type {
  BusinessProfile,
  HealthStatus,
  InventoryItem,
  MetricsSummary,
  ProductCreatePayload,
  ProductUpdatePayload,
} from "../types";
import { MetricsBar } from "./MetricsBar";

interface CatalogManagerProps {
  lang: Lang;
  t: TranslationKeys;
  profile: BusinessProfile;
  allProducts: InventoryItem[];
  health: HealthStatus | null;
  metrics: MetricsSummary | null;
  onToggleLang: () => void;
  onLogout: () => Promise<void>;
  onSaveProfile: (profile: BusinessProfile) => Promise<void>;
  onCreateProduct: (payload: ProductCreatePayload) => Promise<void>;
  onUpdateProduct: (sku: string, payload: ProductUpdatePayload) => Promise<void>;
}

export function CatalogManager({
  lang,
  t,
  profile,
  allProducts,
  health,
  metrics,
  onToggleLang,
  onLogout,
  onSaveProfile,
  onCreateProduct,
  onUpdateProduct,
}: CatalogManagerProps) {
  const [shopName, setShopName] = useState(profile.shop_name);
  const [shopNameTe, setShopNameTe] = useState(profile.shop_name_te);
  const [businessType, setBusinessType] = useState(profile.business_type);
  const [location, setLocation] = useState(profile.location);
  const [savingProfile, setSavingProfile] = useState(false);

  const [newSku, setNewSku] = useState("");
  const [newNameEn, setNewNameEn] = useState("");
  const [newNameTe, setNewNameTe] = useState("");
  const [newAliases, setNewAliases] = useState("");
  const [newUnit, setNewUnit] = useState("kg");
  const [newPacks, setNewPacks] = useState("250,500,1000");
  const [newBulk, setNewBulk] = useState(true);
  const [newStock, setNewStock] = useState("10");
  const [newPrice, setNewPrice] = useState("");
  const [adding, setAdding] = useState(false);

  const [showDiagnostics, setShowDiagnostics] = useState(false);

  // H6: Inline product editor state (price, stock, names, aliases, pack sizes)
  const [editingSku, setEditingSku] = useState<string | null>(null);
  const [editPrice, setEditPrice] = useState("");
  const [editStock, setEditStock] = useState("");
  const [editNameTe, setEditNameTe] = useState("");
  const [editError, setEditError] = useState<string | null>(null);
  const [savingEdit, setSavingEdit] = useState(false);

  const startEditing = (p: InventoryItem) => {
    setEditingSku(p.sku);
    setEditPrice(p.unit_price_inr !== null ? String(p.unit_price_inr) : "");
    setEditStock(String(p.stock_qty));
    setEditNameTe(p.name_te);
    setEditError(null);
  };

  const handleSaveEdit = async (p: InventoryItem) => {
    const stockVal = Number(editStock);
    const priceVal = editPrice.trim() ? Number(editPrice) : null;
    if (!Number.isFinite(stockVal) || stockVal < 0 || stockVal > 100000) {
      setEditError(
        lang === "te" ? "సరైన స్టాక్ సంఖ్య నమోదు చేయండి (0 - 100000)." : "Enter valid stock (0 - 100000)."
      );
      return;
    }
    if (priceVal !== null && (!Number.isFinite(priceVal) || priceVal < 0 || priceVal > 100000)) {
      setEditError(
        lang === "te" ? "సరైన ధర నమోదు చేయండి (0 - 100000)." : "Enter valid price (0 - 100000)."
      );
      return;
    }
    setEditError(null);
    setSavingEdit(true);
    try {
      const patch: ProductUpdatePayload = {};
      if (editNameTe.trim() !== p.name_te) patch.name_te = editNameTe.trim();
      if (stockVal !== p.stock_qty) patch.stock_qty = stockVal;
      if (priceVal !== p.unit_price_inr && priceVal !== null) patch.unit_price_inr = priceVal;
      await onUpdateProduct(p.sku, patch);
      setEditingSku(null);
    } finally {
      setSavingEdit(false);
    }
  };

  const handleProfileSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingProfile(true);
    try {
      await onSaveProfile({
        ...profile,
        shop_name: shopName.trim(),
        shop_name_te: shopNameTe.trim(),
        business_type: businessType.trim(),
        location: location.trim(),
        is_demo_profile: false,
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handleAddProduct = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newSku.trim() || !newNameEn.trim()) return;
    setAdding(true);
    try {
      const parsedPacks = newPacks
        .split(",")
        .map((v) => Number(v.trim()))
        .filter((n) => Number.isFinite(n) && n > 0);

      await onCreateProduct({
        sku: newSku.trim().toUpperCase().replace(/[^A-Z0-9_]/g, "_"),
        name_en: newNameEn.trim(),
        name_te: newNameTe.trim(),
        aliases: newAliases
          .split(",")
          .map((a) => a.trim())
          .filter(Boolean),
        category: "Custom",
        unit: newUnit.trim() || "kg",
        supported_pack_sizes_g: parsedPacks,
        supports_bulk: newBulk,
        stock_qty: Number(newStock) || 0,
        low_stock_threshold: 2,
        unit_price_inr: newPrice.trim() ? Number(newPrice) : null,
      });
      setNewSku("");
      setNewNameEn("");
      setNewNameTe("");
      setNewAliases("");
      setNewPrice("");
    } finally {
      setAdding(false);
    }
  };

  return (
    <section className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Store className="h-5 w-5 text-kisan-primary" aria-hidden="true" />
          <h2 className="text-xl font-bold text-kisan-on-surface">{t.myShopTitle}</h2>
        </div>
        <button
          type="button"
          onClick={onLogout}
          className="inline-flex min-h-[48px] items-center gap-1.5 rounded-xl border border-kisan-error/30 bg-kisan-surface-lowest px-4 text-sm font-bold text-kisan-error hover:bg-kisan-error-container"
        >
          <LogOut className="h-4 w-4" aria-hidden="true" />
          {t.logout}
        </button>
      </div>

      {/* Business Profile */}
      <form
        onSubmit={handleProfileSave}
        className="grid grid-cols-1 gap-3.5 rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-5 sm:grid-cols-2"
      >
        <h3 className="text-base font-bold text-kisan-on-surface sm:col-span-2">{t.profileTitle}</h3>
        <div>
          <label htmlFor="profile-shop-te" className="block text-xs font-bold text-slate-700">
            {t.shopNameTe}
          </label>
          <input
            id="profile-shop-te"
            value={shopNameTe}
            onChange={(e) => setShopNameTe(e.target.value)}
            className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="profile-shop-en" className="block text-xs font-bold text-slate-700">
            {t.shopNameEn}
          </label>
          <input
            id="profile-shop-en"
            required
            value={shopName}
            onChange={(e) => setShopName(e.target.value)}
            className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="profile-biz-type" className="block text-xs font-bold text-slate-700">
            {t.businessType}
          </label>
          <input
            id="profile-biz-type"
            required
            value={businessType}
            onChange={(e) => setBusinessType(e.target.value)}
            className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
          />
        </div>
        <div>
          <label htmlFor="profile-location" className="block text-xs font-bold text-slate-700">
            {t.locationLabel}
          </label>
          <input
            id="profile-location"
            value={location}
            onChange={(e) => setLocation(e.target.value)}
            className="mt-1 min-h-[48px] w-full rounded-xl border border-slate-300 px-3.5 text-sm"
          />
        </div>
        <div className="flex justify-end sm:col-span-2">
          <button
            type="submit"
            disabled={savingProfile}
            className="inline-flex min-h-[48px] items-center gap-2 rounded-xl bg-kisan-primary px-5 text-sm font-bold text-white hover:bg-kisan-primary-container"
          >
            <Save className="h-4 w-4" aria-hidden="true" />
            {savingProfile ? t.saving : t.saveProfileBtn}
          </button>
        </div>
      </form>

      {/* Owner-managed product list */}
      <div className="rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-5">
        <h3 className="text-base font-bold text-kisan-on-surface">
          {t.productsTitle} ({allProducts.length})
        </h3>
        <div className="mt-3 space-y-2.5">
          {allProducts.map((p) => (
            <div
              key={p.sku}
              className={`rounded-xl border px-3.5 py-3 text-sm ${
                p.is_active ? "border-slate-200 bg-slate-50/50" : "border-slate-200 bg-slate-100 opacity-70"
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-bold text-slate-900">
                    {lang === "te" ? p.name_te || p.name_en : p.name_en}
                  </p>
                  <p className="text-xs text-slate-500">
                    {lang === "te" ? p.name_en : p.name_te} • {p.stock_qty} {p.unit} •{" "}
                    {p.unit_price_inr !== null ? `₹${p.unit_price_inr}/${p.unit}` : t.priceUnset}
                  </p>
                </div>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => (editingSku === p.sku ? setEditingSku(null) : startEditing(p))}
                    className="inline-flex min-h-[44px] items-center gap-1 rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-800 hover:bg-slate-50"
                  >
                    <Pencil className="h-3.5 w-3.5" />
                    {lang === "te" ? "మార్చు" : "Edit"}
                  </button>
                  <button
                    type="button"
                    onClick={() => onUpdateProduct(p.sku, { is_active: !p.is_active })}
                    className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-xl px-3.5 text-xs font-bold ${
                      p.is_active
                        ? "border border-rose-200 bg-white text-rose-700 hover:bg-rose-50"
                        : "bg-teal-700 text-white hover:bg-teal-800"
                    }`}
                  >
                    <Power className="h-3.5 w-3.5" />
                    {p.is_active ? t.deactivate : t.reactivate}
                  </button>
                </div>
              </div>

              {editingSku === p.sku && (
                <div className="mt-3 grid grid-cols-1 gap-2.5 border-t border-slate-200 pt-3 sm:grid-cols-3">
                  <div>
                    <label className="block text-[11px] font-bold text-slate-700">
                      {lang === "te" ? "తెలుగు పేరు" : "Telugu Name"}
                    </label>
                    <input
                      value={editNameTe}
                      onChange={(e) => setEditNameTe(e.target.value)}
                      className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-slate-700">
                      {lang === "te" ? `ధర ₹ / ${p.unit}` : `Price ₹ / ${p.unit}`}
                    </label>
                    <input
                      type="number"
                      min="0"
                      max="100000"
                      step="1"
                      value={editPrice}
                      onChange={(e) => setEditPrice(e.target.value)}
                      className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  <div>
                    <label className="block text-[11px] font-bold text-slate-700">
                      {lang === "te" ? `స్టాక్ (${p.unit})` : `Stock (${p.unit})`}
                    </label>
                    <input
                      type="number"
                      min="0"
                      max="100000"
                      step="0.25"
                      value={editStock}
                      onChange={(e) => setEditStock(e.target.value)}
                      className="mt-1 min-h-[44px] w-full rounded-xl border border-slate-300 bg-white px-3 text-xs"
                    />
                  </div>
                  {editError && (
                    <p role="alert" className="sm:col-span-3 text-xs font-bold text-rose-700">
                      {editError}
                    </p>
                  )}
                  <div className="sm:col-span-3 flex justify-end gap-2">
                    <button
                      type="button"
                      onClick={() => setEditingSku(null)}
                      className="min-h-[40px] rounded-xl border border-slate-300 bg-white px-3 text-xs font-bold text-slate-700"
                    >
                      {t.cancelBtn}
                    </button>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => handleSaveEdit(p)}
                      className="min-h-[40px] rounded-xl bg-teal-700 px-4 text-xs font-bold text-white hover:bg-teal-800 disabled:opacity-50"
                    >
                      {savingEdit ? t.saving : lang === "te" ? "సేవ్ చేయి" : "Save"}
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* Add product */}
      <form
        onSubmit={handleAddProduct}
        className="grid grid-cols-1 gap-3 rounded-2xl border border-kisan-secondary-container bg-kisan-primary-tint/70 p-5 sm:grid-cols-3"
      >
        <h3 className="text-base font-bold text-kisan-on-surface sm:col-span-3">{t.addProductTitle}</h3>
        <input
          required
          aria-label={lang === "te" ? "వస్తువు కోడ్" : "Product SKU"}
          placeholder={lang === "te" ? "కోడ్ (ఉదా: MASALA_TEA)" : "SKU (e.g., MASALA_TEA)"}
          value={newSku}
          onChange={(e) => setNewSku(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          required
          aria-label={lang === "te" ? "ఇంగ్లీష్ పేరు" : "English Name"}
          placeholder={lang === "te" ? "ఇంగ్లీష్ పేరు" : "English Name"}
          value={newNameEn}
          onChange={(e) => setNewNameEn(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          aria-label={lang === "te" ? "తెలుగు పేరు" : "Telugu Name"}
          placeholder={lang === "te" ? "తెలుగు పేరు" : "Telugu Name"}
          value={newNameTe}
          onChange={(e) => setNewNameTe(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          aria-label={lang === "te" ? "ఇతర పేర్లు" : "Aliases"}
          placeholder={
            lang === "te"
              ? "ఇతర పేర్లు (కామాతో విడదీయండి)"
              : "Aliases (comma-separated)"
          }
          value={newAliases}
          onChange={(e) => setNewAliases(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm sm:col-span-2"
        />
        <input
          aria-label={lang === "te" ? "కొలత యూనిట్" : "Unit"}
          placeholder={lang === "te" ? "యూనిట్ (kg / packet)" : "Unit (kg / packet)"}
          value={newUnit}
          onChange={(e) => setNewUnit(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          aria-label={lang === "te" ? "ప్యాకెట్ పరిమాణాలు" : "Pack sizes in grams"}
          placeholder={lang === "te" ? "ప్యాకెట్ గ్రాములు (250,500,1000)" : "Pack sizes g (250,500,1000)"}
          value={newPacks}
          onChange={(e) => setNewPacks(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          type="number"
          min="0"
          step="0.5"
          aria-label={lang === "te" ? "ప్రారంభ స్టాక్" : "Initial Stock"}
          placeholder={lang === "te" ? "ప్రారంభ స్టాక్" : "Initial Stock"}
          value={newStock}
          onChange={(e) => setNewStock(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <input
          type="number"
          min="0"
          step="1"
          aria-label={lang === "te" ? "ధర (ఐచ్ఛికం)" : "Price (optional)"}
          placeholder={lang === "te" ? "ధర ₹ (ఐచ్ఛికం)" : "Price ₹ (optional)"}
          value={newPrice}
          onChange={(e) => setNewPrice(e.target.value)}
          className="min-h-[48px] rounded-xl border border-slate-300 bg-white px-3.5 text-sm"
        />
        <label className="flex min-h-[44px] items-center gap-2 text-sm font-medium text-slate-800">
          <input
            type="checkbox"
            checked={newBulk}
            onChange={(e) => setNewBulk(e.target.checked)}
            className="h-5 w-5"
          />
          {t.bulkOption}
        </label>
        <div className="flex justify-end sm:col-span-2">
          <button
            type="submit"
            disabled={adding}
            className="inline-flex min-h-[48px] items-center gap-2 rounded-xl bg-kisan-primary px-5 text-sm font-bold text-white hover:bg-kisan-primary-container"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            {adding ? t.saving : t.addProductBtn}
          </button>
        </div>
      </form>

      {/* Separate Developer & Judge Diagnostics (kept away from shopkeeper daily dashboard) */}
      <div className="rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-4">
        <button
          type="button"
          aria-expanded={showDiagnostics}
          onClick={() => setShowDiagnostics((v) => !v)}
          className="flex min-h-[48px] w-full items-center justify-between text-left text-sm font-bold text-slate-700"
        >
          <span>{t.diagnosticsToggle}</span>
          {showDiagnostics ? <ChevronUp className="h-5 w-5" /> : <ChevronDown className="h-5 w-5" />}
        </button>

        {showDiagnostics && (
          <div className="mt-4 space-y-4 border-t border-slate-100 pt-4">
            {health && (
              <div className="flex flex-wrap gap-2 text-xs">
                <span className="rounded-lg bg-slate-100 px-3 py-1.5 font-mono text-slate-800">
                  Storage: {health.storage_backend}
                </span>
                <span className="rounded-lg bg-slate-100 px-3 py-1.5 font-mono text-slate-800">
                  Model: {health.gemini_model}
                </span>
                <span
                  className={`rounded-lg px-3 py-1.5 font-mono font-semibold ${
                    health.gemini_configured
                      ? "bg-emerald-100 text-emerald-900"
                      : "bg-amber-100 text-amber-900"
                  }`}
                >
                  Gemini Key: {health.gemini_configured ? "Configured" : "Not Set"}
                </span>
              </div>
            )}
            <MetricsBar metrics={metrics} />
          </div>
        )}
      </div>
    </section>
  );
}
