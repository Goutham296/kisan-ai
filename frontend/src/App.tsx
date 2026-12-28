import { useCallback, useEffect, useRef, useState } from "react";
import { Boxes, ClipboardList, Home, PackageCheck, Sparkles, Store } from "lucide-react";
import { api, setCsrfToken } from "./api/client";
import { AuthGate } from "./components/AuthGate";
import { CatalogManager } from "./components/CatalogManager";
import { ConfirmationCard } from "./components/ConfirmationCard";
import { InventoryView } from "./components/InventoryView";
import { OrdersView } from "./components/OrdersView";
import { PackingBoard } from "./components/PackingBoard";
import { PwaStatusBar } from "./components/PwaStatusBar";
import { StockEnquiryCard } from "./components/StockEnquiryCard";
import { VoiceRecorder } from "./components/VoiceRecorder";
import { translations, type Lang } from "./i18n/translations";
import type {
  AuthStatus,
  BusinessProfile,
  HealthStatus,
  InventoryItem,
  MetricsSummary,
  OrderCreatePayload,
  OrderRecord,
  OrderSource,
  ProductCreatePayload,
  ProductUpdatePayload,
  VoiceParseResponse,
} from "./types";

type NavSection = "home" | "orders" | "packing" | "stock" | "shop";

export function App() {
  const [lang, setLang] = useState<Lang>(() => {
    const saved = typeof window !== "undefined" ? window.localStorage.getItem("kisan_ai_lang") : null;
    return saved === "en" ? "en" : "te";
  });
  const t = translations[lang];

  const [auth, setAuth] = useState<AuthStatus | null>(null);
  const [activeTab, setActiveTab] = useState<NavSection>("home");

  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [profile, setProfile] = useState<BusinessProfile | null>(null);
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [orders, setOrders] = useState<OrderRecord[]>([]);
  const [metrics, setMetrics] = useState<MetricsSummary | null>(null);

  const [isParsing, setIsParsing] = useState(false);
  const activeParseSeqRef = useRef(0);
  const [proposal, setProposal] = useState<{
    id: string;
    data: VoiceParseResponse;
    source: OrderSource;
    receivedAtMs: number;
  } | null>(null);
  const [banner, setBanner] = useState<{ type: "error" | "success"; text: string } | null>(null);

  const toggleLang = () => {
    setLang((prev) => {
      const next: Lang = prev === "te" ? "en" : "te";
      window.localStorage.setItem("kisan_ai_lang", next);
      document.documentElement.lang = next;
      return next;
    });
  };

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const refreshData = useCallback(async () => {
    try {
      const [h, prof, inv, ord, met] = await Promise.all([
        api.getHealth(),
        api.getBusinessProfile(),
        api.getInventory(true),
        api.getOrders(),
        api.getMetrics(),
      ]);
      setHealth(h);
      setProfile(prof);
      setInventory(inv);
      setOrders(ord);
      setMetrics(met);
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not load shop data.",
      });
    }
  }, []);

  const checkAuth = useCallback(async () => {
    try {
      const status = await api.getAuthStatus();
      setAuth(status);
      setCsrfToken(status.csrf_token);
      if (status.authenticated) {
        await refreshData();
      }
    } catch {
      setAuth({ authenticated: false, role: null, pin_configured: false, csrf_token: null, expires_at: null });
    }
  }, [refreshData]);

  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  const handleSetupPin = async (pin: string) => {
    const status = await api.setupPin(pin);
    setAuth(status);
    setCsrfToken(status.csrf_token);
    await refreshData();
  };

  const handleLoginPin = async (pin: string) => {
    const status = await api.loginWithPin(pin);
    setAuth(status);
    setCsrfToken(status.csrf_token);
    await refreshData();
  };

  const handleEnterDemo = async () => {
    const status = await api.enterDemoMode();
    setAuth(status);
    setCsrfToken(status.csrf_token);
    await refreshData();
  };

  const handleLogout = async () => {
    // N4: Invalidate any in-flight voice parse so late responses never leak into next session
    activeParseSeqRef.current += 1;
    const status = await api.logout();
    setAuth(status);
    setCsrfToken(null);
    setProposal(null);
    setBanner(null);
    setActiveTab("home");
  };

  const handleAudioCaptured = async (blob: Blob, mimeType: string) => {
    setBanner(null);
    const seq = ++activeParseSeqRef.current;
    setIsParsing(true);
    try {
      const data = await api.parseAudio(blob, mimeType);
      if (seq !== activeParseSeqRef.current) return;
      setProposal({
        id: `p-${seq}-${Date.now()}`,
        data,
        source: "voice",
        receivedAtMs: Date.now(),
      });
    } catch (err) {
      if (seq !== activeParseSeqRef.current) return;
      setBanner({
        type: "error",
        text: lang === "te" ? t.voiceUnavailableNotice : err instanceof Error ? err.message : t.voiceUnavailableNotice,
      });
    } finally {
      if (seq === activeParseSeqRef.current) setIsParsing(false);
    }
  };

  const handleTextSubmitted = async (text: string) => {
    setBanner(null);
    const seq = ++activeParseSeqRef.current;
    setIsParsing(true);
    try {
      const data = await api.parseText(text);
      if (seq !== activeParseSeqRef.current) return;
      setProposal({
        id: `p-${seq}-${Date.now()}`,
        data,
        source: "text",
        receivedAtMs: Date.now(),
      });
    } catch (err) {
      if (seq !== activeParseSeqRef.current) return;
      setBanner({
        type: "error",
        text: lang === "te" ? t.voiceUnavailableNotice : err instanceof Error ? err.message : t.voiceUnavailableNotice,
      });
    } finally {
      if (seq === activeParseSeqRef.current) setIsParsing(false);
    }
  };

  const handleConfirmOrder = async (payload: OrderCreatePayload) => {
    setBanner(null);
    try {
      const saved = await api.confirmOrder(payload);
      setProposal(null);
      setBanner({
        type: "success",
        text:
          lang === "te"
            ? `${saved.customer_name} ఆర్డర్ (${saved.id}) ప్యాకింగ్ బోర్డ్‌కు చేర్చబడింది.`
            : `Order ${saved.id} for ${saved.customer_name} added to Packing Board.`,
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not save order.",
      });
    }
  };

  const handleRestock = async (sku: string, deltaQty: number, clientRequestId?: string) => {
    setBanner(null);
    try {
      const reqId =
        clientRequestId || `restock-${sku}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      const updated = await api.restockItem(sku, deltaQty, reqId);
      setProposal(null);
      setBanner({
        type: "success",
        text:
          lang === "te"
            ? `${updated.name_te || updated.name_en} స్టాక్ ${updated.stock_qty} ${updated.unit} కు అప్‌డేట్ అయింది.`
            : `Restocked ${updated.name_en}: now ${updated.stock_qty} ${updated.unit}.`,
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Restock failed.",
      });
    }
  };

  const handleAdvanceStatus = async (
    orderId: string,
    nextStatus: "pending" | "packing" | "ready" | "dispatched"
  ) => {
    setBanner(null);
    try {
      await api.updateOrderStatus(orderId, nextStatus);
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to update status.",
      });
    }
  };

  const handleCancelOrder = async (orderId: string, reason?: string) => {
    setBanner(null);
    try {
      await api.cancelOrder(orderId, reason);
      setBanner({
        type: "success",
        text:
          lang === "te"
            ? `ఆర్డర్ ${orderId} రద్దు చేయబడింది మరియు స్టాక్ తిరిగి జమ చేయబడింది.`
            : `Order ${orderId} cancelled and inventory restored.`,
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Could not cancel order.",
      });
    }
  };

  const handleSaveProfile = async (nextProfile: BusinessProfile) => {
    setBanner(null);
    try {
      await api.updateBusinessProfile(nextProfile);
      setBanner({
        type: "success",
        text: lang === "te" ? "షాపు వివరాలు సేవ్ చేయబడ్డాయి." : "Business profile saved.",
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to save profile.",
      });
    }
  };

  const handleCreateProduct = async (payload: ProductCreatePayload) => {
    setBanner(null);
    try {
      await api.createProduct(payload);
      setBanner({
        type: "success",
        text: lang === "te" ? "కొత్త వస్తువు చేర్చబడింది." : "Product added to catalog.",
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to add product.",
      });
    }
  };

  const handleUpdateProduct = async (sku: string, payload: ProductUpdatePayload) => {
    setBanner(null);
    try {
      await api.updateProduct(sku, payload);
      setBanner({
        type: "success",
        text: lang === "te" ? "వస్తువు వివరాలు మార్చబడ్డాయి." : "Product updated.",
      });
      await refreshData();
    } catch (err) {
      setBanner({
        type: "error",
        text: err instanceof Error ? err.message : "Failed to update product.",
      });
    }
  };

  if (!auth) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-kisan-surface text-base font-semibold text-kisan-on-surface-variant">
        {t.appName}...
      </div>
    );
  }

  if (!auth.authenticated) {
    return (
      <AuthGate
        lang={lang}
        t={t}
        pinConfigured={auth.pin_configured}
        onToggleLang={toggleLang}
        onSetupPin={handleSetupPin}
        onLoginPin={handleLoginPin}
        onEnterDemo={handleEnterDemo}
      />
    );
  }

  const navItems: { id: NavSection; label: string; icon: typeof Home }[] = [
    { id: "home", label: t.navHome, icon: Home },
    { id: "orders", label: t.navOrders, icon: ClipboardList },
    { id: "packing", label: t.navPacking, icon: PackageCheck },
    { id: "stock", label: t.navStock, icon: Boxes },
    { id: "shop", label: t.navMyShop, icon: Store },
  ];

  const shopDisplayName =
    profile && (lang === "te" ? profile.shop_name_te || profile.shop_name : profile.shop_name);

  const pendingPackCount = orders.filter(
    (o) => o.status === "pending" || o.status === "packing"
  ).length;
  const lowStockCount = inventory.filter(
    (i) => i.is_active && i.stock_qty <= i.low_stock_threshold
  ).length;

  return (
    <div className="min-h-screen overflow-x-hidden bg-kisan-surface pb-24 text-kisan-on-surface md:pb-10">
      {/* Stitch Deep Forest-Slate Header (#0B2528) */}
      <header className="sticky top-0 z-20 border-b border-white/10 bg-kisan-header text-white shadow-sm">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-kisan-primary-container text-kisan-secondary-container">
              <Sparkles className="h-5 w-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <h1 className="truncate font-display text-lg font-bold tracking-tight sm:text-xl">
                {t.appName}
              </h1>
              <p className="truncate text-xs text-kisan-secondary-container/90">
                {shopDisplayName || t.tagline}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={toggleLang}
            aria-label={lang === "te" ? "Switch to English" : "తెలుగులోకి మార్చండి"}
            className="min-h-[44px] shrink-0 rounded-xl border border-white/20 bg-kisan-primary-container px-4 text-sm font-bold text-white transition-colors duration-150 hover:bg-kisan-primary"
          >
            {lang === "te" ? "English" : "తెలుగు"}
          </button>
        </div>

        {/* Desktop 5-section navigation */}
        <nav
          aria-label="Primary navigation"
          className="hidden border-t border-white/10 bg-kisan-primary/50 md:block"
        >
          <div className="mx-auto flex max-w-6xl gap-1 px-4">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  aria-current={active ? "page" : undefined}
                  onClick={() => setActiveTab(item.id)}
                  className={`flex min-h-[48px] items-center gap-2 border-b-[3px] px-4 text-sm font-bold transition-colors duration-150 ${
                    active
                      ? "border-kisan-secondary-container bg-white/10 text-white"
                      : "border-transparent text-kisan-secondary-container/80 hover:text-white"
                  }`}
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </nav>
      </header>

      {/* Isolated Judge Demo Banner */}
      {auth.role === "demo" && (
        <div
          role="note"
          className="border-b border-kisan-warning/25 bg-kisan-warning-container px-4 py-2 text-center text-xs font-bold text-kisan-on-warning-container"
        >
          {t.demoBanner}
        </div>
      )}

      <main className="mx-auto mt-4 max-w-6xl space-y-4 px-4">
        <PwaStatusBar t={t} />

        {banner && (
          <div
            role="status"
            className={`rounded-2xl border px-4 py-3 text-sm font-bold ${
              banner.type === "error"
                ? "border-kisan-error/30 bg-kisan-error-container text-kisan-on-error-container"
                : "border-kisan-success/30 bg-kisan-success-container text-kisan-success"
            }`}
          >
            {banner.text}
          </div>
        )}

        {activeTab === "home" && (
          <div className="space-y-4">
            {/* Live Shop Summary Strip (real backend counts, tabular-nums) */}
            <div className="grid grid-cols-3 gap-2.5 sm:gap-3">
              <button
                type="button"
                onClick={() => setActiveTab("orders")}
                className="flex min-h-[76px] flex-col justify-between rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-3 text-left transition-colors hover:border-kisan-primary"
              >
                <span className="text-xs font-semibold text-kisan-on-surface-variant">
                  {t.todayOrdersLabel}
                </span>
                <span className="font-display text-2xl font-bold tabular-nums text-kisan-primary">
                  {orders.length}
                </span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("packing")}
                className="flex min-h-[76px] flex-col justify-between rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-3 text-left transition-colors hover:border-kisan-primary"
              >
                <span className="text-xs font-semibold text-kisan-on-surface-variant">
                  {t.pendingPackingLabel}
                </span>
                <span className="font-display text-2xl font-bold tabular-nums text-kisan-info">
                  {pendingPackCount}
                </span>
              </button>
              <button
                type="button"
                onClick={() => setActiveTab("stock")}
                className={`flex min-h-[76px] flex-col justify-between rounded-2xl border p-3 text-left transition-colors ${
                  lowStockCount > 0
                    ? "border-kisan-warning/40 bg-kisan-warning-container/60"
                    : "border-kisan-outline-variant bg-kisan-surface-lowest hover:border-kisan-primary"
                }`}
              >
                <span className="text-xs font-semibold text-kisan-on-surface-variant">
                  {t.lowStockCountLabel}
                </span>
                <span
                  className={`font-display text-2xl font-bold tabular-nums ${
                    lowStockCount > 0 ? "text-kisan-on-warning-container" : "text-kisan-success"
                  }`}
                >
                  {lowStockCount}
                </span>
              </button>
            </div>

            <VoiceRecorder
              lang={lang}
              t={t}
              inventory={inventory}
              geminiConfigured={health?.gemini_configured ?? false}
              isParsing={isParsing}
              onAudioCaptured={handleAudioCaptured}
              onTextSubmitted={handleTextSubmitted}
              onManualOrder={handleConfirmOrder}
            />

            {proposal && proposal.data.parsed.intent === "check_stock" && (
              <StockEnquiryCard
                lang={lang}
                t={t}
                response={proposal.data}
                onClose={() => setProposal(null)}
              />
            )}

            {proposal && proposal.data.parsed.intent !== "check_stock" && (
              <ConfirmationCard
                key={proposal.id}
                proposalId={proposal.id}
                lang={lang}
                t={t}
                proposal={proposal.data}
                source={proposal.source}
                receivedAtMs={proposal.receivedAtMs}
                inventory={inventory}
                onConfirmOrder={handleConfirmOrder}
                onConfirmRestock={handleRestock}
                onCancel={() => setProposal(null)}
              />
            )}
          </div>
        )}

        {activeTab === "orders" && (
          <OrdersView lang={lang} t={t} orders={orders} onCancelOrder={handleCancelOrder} />
        )}

        {activeTab === "packing" && (
          <PackingBoard t={t} orders={orders} onAdvanceStatus={handleAdvanceStatus} />
        )}

        {activeTab === "stock" && (
          <InventoryView
            lang={lang}
            t={t}
            inventory={inventory}
            onQuickRestock={handleRestock}
          />
        )}

        {activeTab === "shop" && profile && (
          <CatalogManager
            lang={lang}
            t={t}
            profile={profile}
            allProducts={inventory}
            health={health}
            metrics={metrics}
            onToggleLang={toggleLang}
            onLogout={handleLogout}
            onSaveProfile={handleSaveProfile}
            onCreateProduct={handleCreateProduct}
            onUpdateProduct={handleUpdateProduct}
          />
        )}
      </main>

      {/* Mobile Sticky Bottom 5-Section Nav Bar (≥60px touch targets, Stitch emerald active indicator) */}
      <nav
        aria-label="Mobile navigation"
        className="fixed bottom-0 left-0 right-0 z-30 border-t border-kisan-outline-variant bg-kisan-surface-lowest shadow-md md:hidden"
      >
        <div className="grid grid-cols-5">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                aria-current={active ? "page" : undefined}
                onClick={() => setActiveTab(item.id)}
                className={`flex min-h-[62px] flex-col items-center justify-center gap-0.5 border-t-[3px] px-1 text-[11px] font-bold transition-colors duration-150 ${
                  active
                    ? "border-kisan-primary bg-kisan-primary-tint text-kisan-primary"
                    : "border-transparent text-kisan-on-surface-variant hover:text-kisan-primary"
                }`}
              >
                <Icon className="h-5 w-5" aria-hidden="true" />
                <span className="max-w-full truncate">{item.label}</span>
              </button>
            );
          })}
        </div>
      </nav>
    </div>
  );
}

export default App;
