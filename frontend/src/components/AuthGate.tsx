import { useState } from "react";
import { KeyRound, ShieldCheck, Sparkles, FlaskConical } from "lucide-react";
import type { Lang, TranslationKeys } from "../i18n/translations";

interface AuthGateProps {
  lang: Lang;
  t: TranslationKeys;
  pinConfigured: boolean;
  onToggleLang: () => void;
  onSetupPin: (pin: string) => Promise<void>;
  onLoginPin: (pin: string) => Promise<void>;
  onEnterDemo: () => Promise<void>;
}

export function AuthGate({
  lang,
  t,
  pinConfigured,
  onToggleLang,
  onSetupPin,
  onLoginPin,
  onEnterDemo,
}: AuthGateProps) {
  const [pin, setPin] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!/^\d{6}$/.test(pin)) {
      setError(
        lang === "te"
          ? "దయచేసి సరిగ్గా 6 అంకెల పిన్ నమోదు చేయండి."
          : "Please enter an exact 6-digit numeric PIN."
      );
      return;
    }
    setError(null);
    setBusy(true);
    try {
      if (pinConfigured) {
        await onLoginPin(pin);
      } else {
        await onSetupPin(pin);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed.");
    } finally {
      setBusy(false);
    }
  };

  const handleDemo = async () => {
    setError(null);
    setBusy(true);
    try {
      await onEnterDemo();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo login failed.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-kisan-surface">
      {/* Stitch Deep Forest-Slate Top Bar (#0B2528) */}
      <header className="bg-kisan-header text-white shadow-sm">
        <div className="mx-auto flex max-w-md items-center justify-between px-4 py-3.5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-kisan-primary-container text-kisan-secondary-container">
              <Sparkles className="h-5 w-5" aria-hidden="true" />
            </div>
            <span className="font-display text-lg font-bold tracking-tight">{t.appName}</span>
          </div>
          <button
            type="button"
            onClick={onToggleLang}
            aria-label={lang === "te" ? "Switch to English" : "తెలుగులోకి మార్చండి"}
            className="min-h-[44px] rounded-xl border border-white/20 bg-kisan-primary-container px-3.5 text-sm font-bold text-white hover:bg-kisan-primary"
          >
            {lang === "te" ? "English" : "తెలుగు"}
          </button>
        </div>
      </header>

      <main className="flex flex-1 flex-col items-center justify-center px-4 py-8">
        <div className="w-full max-w-md rounded-2xl border border-kisan-outline-variant bg-kisan-surface-lowest p-6 shadow-xs">
          <h1 className="text-2xl font-bold text-kisan-on-surface">{t.authTitle}</h1>
          <p className="mt-1.5 text-base text-kisan-on-surface-variant">{t.authSubtitle}</p>

          {error && (
            <div
              role="alert"
              className="mt-4 rounded-xl border border-kisan-error/30 bg-kisan-error-container px-4 py-3 text-sm font-semibold text-kisan-on-error-container"
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div className="rounded-2xl border border-kisan-secondary-container bg-kisan-primary-tint p-4">
              <div className="flex items-center gap-2 text-sm font-bold text-kisan-primary">
                {pinConfigured ? (
                  <KeyRound className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <ShieldCheck className="h-4 w-4" aria-hidden="true" />
                )}
                <span>{pinConfigured ? t.enterPinTitle : t.setupPinTitle}</span>
              </div>
              {!pinConfigured && (
                <p className="mt-1 text-xs font-medium text-kisan-primary-container">
                  {t.setupPinDesc}
                </p>
              )}

              <input
                type="password"
                inputMode="numeric"
                maxLength={6}
                autoComplete="one-time-code"
                value={pin}
                onChange={(e) => setPin(e.target.value.replace(/\D/g, "").slice(0, 6))}
                placeholder={t.pinPlaceholder}
                aria-label={t.enterPinTitle}
                className="mt-3 min-h-[54px] w-full rounded-xl border border-kisan-outline-variant bg-kisan-surface-lowest px-4 text-center font-mono text-2xl font-bold tabular-nums tracking-[0.35em] text-kisan-on-surface placeholder:font-sans placeholder:text-sm placeholder:font-normal placeholder:tracking-normal focus:border-kisan-primary"
              />
            </div>

            <button
              type="submit"
              disabled={busy || pin.length !== 6}
              className="min-h-[54px] w-full rounded-xl bg-kisan-primary px-5 text-base font-bold text-white transition-colors duration-150 hover:bg-kisan-primary-container disabled:opacity-50"
            >
              {busy ? t.saving : pinConfigured ? t.loginBtn : t.setupPinBtn}
            </button>
          </form>

          <div className="my-5 flex items-center gap-3 text-xs font-semibold text-kisan-outline">
            <div className="h-px flex-1 bg-kisan-outline-variant" />
            <span>{t.orText}</span>
            <div className="h-px flex-1 bg-kisan-outline-variant" />
          </div>

          <button
            type="button"
            disabled={busy}
            onClick={handleDemo}
            className="flex min-h-[54px] w-full items-center justify-center gap-2 rounded-xl border-2 border-kisan-primary bg-kisan-surface-lowest px-4 text-sm font-bold text-kisan-primary transition-colors duration-150 hover:bg-kisan-primary-tint disabled:opacity-50"
          >
            <FlaskConical className="h-4 w-4" aria-hidden="true" />
            {t.judgeDemoBtn}
          </button>
          <p className="mt-2.5 text-center text-xs text-kisan-on-surface-variant">
            {t.judgeDemoNote}
          </p>
        </div>
      </main>
    </div>
  );
}
