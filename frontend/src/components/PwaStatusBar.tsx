import { useEffect, useState } from "react";
import { Download, RefreshCw, Share, WifiOff, X } from "lucide-react";
import type { TranslationKeys } from "../i18n/translations";

interface BeforeInstallPromptEvent extends Event {
  prompt: () => Promise<void>;
  userChoice: Promise<{ outcome: "accepted" | "dismissed" }>;
}

interface PwaStatusBarProps {
  t: TranslationKeys;
}

function isIosSafari(): boolean {
  if (typeof window === "undefined") return false;
  const ua = window.navigator.userAgent;
  const isIos = /iPad|iPhone|iPod/.test(ua);
  const isStandalone =
    window.matchMedia?.("(display-mode: standalone)").matches ||
    (window.navigator as Navigator & { standalone?: boolean }).standalone === true;
  return isIos && !isStandalone;
}

export function PwaStatusBar({ t }: PwaStatusBarProps) {
  const [isOnline, setIsOnline] = useState<boolean>(() =>
    typeof navigator !== "undefined" ? navigator.onLine : true
  );
  const [installPrompt, setInstallPrompt] = useState<BeforeInstallPromptEvent | null>(null);
  const [showIosHint, setShowIosHint] = useState<boolean>(() => isIosSafari());
  const [waitingWorker, setWaitingWorker] = useState<ServiceWorker | null>(null);

  useEffect(() => {
    const onOnline = () => setIsOnline(true);
    const onOffline = () => setIsOnline(false);
    const onBeforeInstall = (ev: Event) => {
      ev.preventDefault();
      setInstallPrompt(ev as BeforeInstallPromptEvent);
    };
    const onSwUpdate = (ev: Event) => {
      const custom = ev as CustomEvent<ServiceWorker>;
      if (custom.detail) setWaitingWorker(custom.detail);
    };

    window.addEventListener("online", onOnline);
    window.addEventListener("offline", onOffline);
    window.addEventListener("beforeinstallprompt", onBeforeInstall);
    window.addEventListener("kisan-sw-update", onSwUpdate);
    return () => {
      window.removeEventListener("online", onOnline);
      window.removeEventListener("offline", onOffline);
      window.removeEventListener("beforeinstallprompt", onBeforeInstall);
      window.removeEventListener("kisan-sw-update", onSwUpdate);
    };
  }, []);

  const handleInstall = async () => {
    if (!installPrompt) return;
    await installPrompt.prompt();
    await installPrompt.userChoice;
    setInstallPrompt(null);
  };

  const handleApplyUpdate = () => {
    if (!waitingWorker) return;
    waitingWorker.postMessage({ type: "SKIP_WAITING" });
    window.location.reload();
  };

  if (isOnline && !installPrompt && !showIosHint && !waitingWorker) {
    return null;
  }

  return (
    <div className="space-y-2">
      {!isOnline && (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-2xl border border-kisan-error/30 bg-kisan-error-container px-4 py-3 text-sm font-semibold text-kisan-on-error-container"
        >
          <WifiOff className="mt-0.5 h-5 w-5 shrink-0" />
          <div>
            <p className="font-bold">{t.offlineTitle}</p>
            <p className="text-xs font-normal">{t.offlineDesc}</p>
          </div>
        </div>
      )}

      {waitingWorker && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-kisan-info/30 bg-kisan-info-container px-4 py-2.5 text-sm font-semibold text-kisan-on-info-container">
          <span>{t.updateAvailableBtn}</span>
          <button
            type="button"
            onClick={handleApplyUpdate}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-kisan-info px-4 text-xs font-bold text-white hover:opacity-95"
          >
            <RefreshCw className="h-4 w-4" />
            {t.updateAvailableBtn}
          </button>
        </div>
      )}

      {installPrompt && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-kisan-outline-variant bg-kisan-primary-tint px-4 py-2.5 text-sm font-semibold text-kisan-primary">
          <span>{t.appName}</span>
          <button
            type="button"
            onClick={handleInstall}
            className="inline-flex min-h-[44px] items-center gap-1.5 rounded-xl bg-kisan-primary px-4 text-xs font-bold text-white hover:bg-kisan-primary-container"
          >
            <Download className="h-4 w-4" />
            {t.installAppBtn}
          </button>
        </div>
      )}

      {showIosHint && !installPrompt && (
        <div className="flex items-center justify-between gap-2 rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest px-4 py-2.5 text-xs font-semibold text-kisan-on-surface-variant">
          <div className="flex items-center gap-2">
            <Share className="h-4 w-4 shrink-0 text-kisan-primary" />
            <span>{t.iosInstallHint}</span>
          </div>
          <button
            type="button"
            onClick={() => setShowIosHint(false)}
            aria-label={t.closeBtn}
            className="flex min-h-[44px] min-w-[44px] items-center justify-center rounded-xl text-kisan-on-surface-variant hover:bg-kisan-surface-low"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}
    </div>
  );
}
