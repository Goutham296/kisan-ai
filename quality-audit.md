# Kisan AI — Phase 4 Quality, Security & UX Audit

**Audit Date:** 2026-12-28  
**Scope:** Full-stack backend (`backend/app/`), Telugu-first frontend (`frontend/src/`), `Dockerfile`, `infra/setup.sh`, and live local runtime (`http://127.0.0.1:8080`).

---

## 1. Security Review Findings & Remediations
| # | Area | Finding | Severity | Status |
|---|---|---|---|---|
| S1 | Public Owner PIN Setup | `POST /api/auth/setup-pin` could be claimed by an unauthenticated user on a public Cloud Run deployment if `OWNER_PIN_HASH` was unset. | High | **Fixed** (`APP_ENV=production` disables public PIN setup with HTTP `403`; `Dockerfile` sets `APP_ENV=production` & `COOKIE_SECURE=true`). |
| S2 | PIN Brute-Force Spoofing | `_client_key()` trusted client-supplied `X-Forwarded-For`, enabling rate-limit bypass via header spoofing. | High | **Fixed** (removed untrusted `X-Forwarded-For` trust + added persistent `__global_owner_pin__` SQLite rate-limit bucket). |
| S3 | Cross-Judge Demo Contamination | All judges shared one `kisan_ai_demo.db`, so one judge's edits/cancellations affected other judges. | Medium | **Fixed** (each Judge Demo session receives a signed `demo_session_id` backed by an isolated per-session SQLite DB). |
| S4 | Gemini Cost-Abuse Protection | `/api/voice/parse-audio` and `/api/voice/parse-text` lacked per-session throttling. | Medium | **Fixed** (added sliding-window `20 req/min` per-session rate limit returning HTTP `429`). |
| S5 | HTTP Security Headers & Timeouts | Missing `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`; upstream Gemini timeout mapped to generic `502`. | Low | **Fixed** (added security headers middleware + explicit `504 Gateway Timeout` mapping without leaking stack traces). |
| S6 | Secrets & Logging | Checked source code, `.env.example`, `.gitignore`, `Dockerfile`, and `infra/setup.sh`. | Verified | **Pass** — zero hardcoded secrets, zero default PINs, `.env` gitignored, per-secret Secret Manager bindings in `infra/setup.sh`. |
| S7 | Cloud Run Demo Isolation (Future) | Per-session SQLite demo files live on Cloud Run ephemeral container disk (auto-cleared on scale-to-zero, which is good for demo isolation, though multiple concurrent Cloud Run instances won't share a single judge's demo session without sticky routing or Firestore demo namespaces). | Low (Unresolved Risk) | **Documented** for Phase 5 (`--max-instances 1` or Firestore per-session demo subcollection if multi-instance). |

## 2. UX, Accessibility & Responsive Audit (`http://127.0.0.1:8080`)
- **Responsive Overflow:** **0 overflowing elements** verified across `360px`, `390px`, `768px`, `1024px`, and `1440px` (and across all 5 tabs at `360px`).
- **Telugu-First & Clean Dashboard:** Verified natural Telugu default (`కిసాన్ AI`, 5 sections `హోమ్`, `ఆర్డర్లు`, `ప్యాకింగ్`, `స్టాక్ వివరాలు`, `నా షాపు`), `సాధారణ టీ పొడి` + exact 6 pilot products, `0` technical strings on the shopkeeper dashboard, and collapsed-by-default Diagnostics panel.
- **Console & Network:** `0` console errors, `0` failed requests.
- **5 Visual/A11y Polish Fixes Applied:** Fixed AuthGate PIN placeholder clipping, duplicate `+` icon on restock buttons, missing `aria-expanded` on Diagnostics toggle, `<label htmlFor>` + Telugu placeholders in `నా షాపు`, and duplicate language button.
