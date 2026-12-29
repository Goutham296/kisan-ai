# Kisan AI — Telugu Voice-Powered Business Assistant for Bharat

**Event:** Gemini 4 Sprints — Hyderabad Edition (December 28–29, 2026)  
**Track:** Open Innovation — AI for India  
**Developer:** Gouthamraju Dyavanapelly  
**First Real-World Pilot:** Father's tea powder retail & wholesale business in Sircilla, Telangana  

> **Speak. Confirm. Get business done.**  
> **Speak → Understand → Confirm → Act**

---

## 1. Problem & Vision
Millions of Indian small-business owners, retailers, and wholesalers are fluent in their native languages but struggle with English-first billing software, complex dashboards, and manual order/packing tracking.

**Kisan AI** is a **general, owner-configurable, native-language voice business assistant** for shopkeepers across Bharat — starting with Telugu (`te`) as the default language and English (`en`) as an optional toggle. Our first real-world pilot is my father's tea powder retail & wholesale shop in Sircilla, Telangana, configured with his exact six product categories (while allowing any shopkeeper to customize their business profile, products, units, prices, and packing sizes without code changes).

## 2. System Architecture (Provisional — Local SQLite Verified; Cloud Deployment Pending)

![Kisan AI System Architecture](submission-assets/final-gallery/01-system-architecture.png)

- **Frontend (Installable PWA):** React 18 + TypeScript + Vite + locally built Tailwind CSS (Stitch emerald `#003930` / forest-slate `#0B2528` & warm ivory `#F8FAF7` design system, `Noto Sans Telugu` typography, 5-section mobile bottom nav & desktop top nav, `MediaRecorder` audio capture, text & manual order fallback, safe app-shell-only Service Worker that never caches `/api/*`).
- **Backend API:** Python 3.11 + FastAPI (`backend/app/`) serving `/api/*` and the compiled `frontend/dist/` SPA from a single container.
- **Gemini AI Integration:** Official `google-genai==3.12.0` SDK (`client.models.generate_content()`) with configurable `GEMINI_MODEL` (default: `gemini-3.5-flash-lite`), flat inline JSON schema (`PARSED_VOICE_COMMAND_SCHEMA`), active catalog grounding, Telugu/Telangana aliases & fractions, prompt-injection isolation (`<untrusted_shopkeeper_instruction>`), bounded 20s timeout (`HTTP 504`), and strict server-side Pydantic validation.
- **Deterministic Business Logic:** All packing math (`250g`, `500g`, `1kg`, bulk wholesale, discrete packets), inventory deduction, duplicate order/restock idempotency, and forward-only packing transitions (`pending → packing → ready → dispatched`) run deterministically inside atomic backend transactions — Gemini **never** mutates the database directly.
- **Dual Storage Adapters:**
  - Local / Judge Demo: SQLite (`WAL`, `BEGIN IMMEDIATE`) with bounded LRU per-judge isolated demo databases.
  - Production: Cloud Firestore Standard Native (`asia-south1`) with durable `FirestoreAuthStateStore`.

## 3. Verified Bilingual Application Gallery (`submission-assets/final-gallery/`, Synthetic Judge Demo Data)

| Screen | Screenshot |
|---|---|
| **Mobile Home — Telugu Default (390×844)** | ![Mobile Home Telugu](submission-assets/final-gallery/02-mobile-home-telugu.png) |
| **Mobile Home — English Toggle (390×844)** | ![Mobile Home English](submission-assets/final-gallery/03-mobile-home-english.png) |
| **Live Gemini Order Confirmation (English)** | ![Gemini Confirmation English](submission-assets/final-gallery/04-gemini-order-confirmation-english.png) |
| **Live Gemini Order Confirmation (Telugu)** | ![Gemini Confirmation Telugu](submission-assets/07-gemini-telugu-confirmation.png) |
| **Multi-Product Orders Queue (English)** | ![Orders Queue English](submission-assets/final-gallery/05-multi-product-orders-english.png) |
| **Smart 4-Column Packing Board (English)** | ![Packing Board English](submission-assets/final-gallery/06-smart-packing-board-english.png) |
| **6-Product Inventory Management (English)** | ![Inventory Management English](submission-assets/final-gallery/07-inventory-management-english.png) |

## 4. Verified Features & Security Controls
- **6-Digit Owner PIN + Isolated Judge Demo Mode:** PBKDF2-HMAC-SHA256 PIN hashing, HTTP-only signed session cookies, double-submit CSRF protection, spoof-resistant global + per-IP brute-force lockout, persistent logout token revocation, and per-judge isolated demo SQLite databases (bounded LRU + TTL).
- **Mandatory Human Confirmation Gate:** Every AI-extracted order or restock renders in an editable multi-item `ConfirmationCard` before any inventory change occurs; unsupported products (`UNKNOWN`) never preselect a fallback SKU.
- **DB-Verified Stock Enquiries:** Spoken Telugu TTS and on-screen stock summaries are derived strictly from verified database quantities, never from model-generated numbers.
- **Hardened Static SPA & Uploads:** Symlink/path-traversal containment on SPA serving, chunked 5 MB audio upload cap, iOS Safari `audio/m4a` & `audio/x-m4a` → `audio/mp4` normalization, non-root Docker `appuser`, and production startup refusal without `OWNER_PIN_HASH` & `SESSION_SIGNING_KEY`.

## 5. Automated Test & Live Gemini Evidence
- **Backend Automated Tests (`pytest`):** **52 passed, 0 failed, 0 warnings** (includes 6 independent security QA regression tests & 11 Phase 4E/4G hardening tests).
- **Frontend Automated Tests (`node --test`):** **13 passed, 0 failed** (behavioral UI & bilingual TTS tests, 100% Telugu/English key parity, PWA manifest & SW security tests).
- **Frontend Production Build (`tsc -b && vite build`):** **PASS** (`69.10 kB` gzip JS, `4.83 kB` gzip CSS).
- **Live Gemini Verification (`gemini-3.5-flash-lite` via `client.models.generate_content()`):**
  - **Live Telugu Text (`POST /api/voice/parse-text`):** **PASS** — `HTTP 200`, `2,258 ms` backend (`1,875 ms` direct SDK), extracted `రమేష్`, `LAMSA_MIX_TEA`, `2.0 kg`, `500 g` → confirmed `ORD-EBDBBFF02A9D` (`4 × 500 g packs`), Packing Board `pending → packing`, stock `20.0 → 18.0 kg`.
  - **Live English Text (`POST /api/voice/parse-text`):** **PASS** — `HTTP 200`, extracted `Ramesh`, `Lamsa Mix Tea Powder`, `2 kg`, `500 g` → `4 × 500 g packs` with mandatory human confirmation (`04-gemini-order-confirmation-english.png`).
  - **Live Synthesized Telugu Audio (`POST /api/voice/parse-audio`, 167 KB 16 kHz WAV via macOS `Geeta te_IN`):** **PASS** — `HTTP 200`, `2,979 ms` backend (`3,051 ms` E2E), `confidence: 0.98`. *(Physical human handset microphone recording in a real shop remains `NOT VERIFIED`.)*

## 6. Local Setup & Run
```bash
cp .env.example .env
# Add your GEMINI_API_KEY in .env (chmod 600 .env)

python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.lock
npm --prefix frontend install
npm --prefix frontend run build

cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8080
```
Open **http://127.0.0.1:8080** and click **Judge Demo Mode** (`డెమో చూడండి`) or configure your 6-digit Owner PIN.

### Run All Tests
```bash
PYTHONPATH=backend:backend/tests backend/.venv/bin/pytest -v backend/tests
node --test frontend/tests/*.test.mjs
npm --prefix frontend run build
```

## 7. Deployment Options

### Primary Target: Google Cloud Run (`asia-south1`, `min-instances=0`) + Cloud Firestore
Once organizer-funded GCP credits are confirmed active through judging:
```bash
chmod +x infra/setup.sh
PROJECT_ID=gen-lang-client-0978383243 REGION=asia-south1 BILLING_ACCOUNT_ID=<ORGANIZER_BILLING_ACCOUNT_ID> ./infra/setup.sh
```
See [infra/setup.sh](infra/setup.sh) and [Dockerfile](Dockerfile) for least-privilege service accounts (`kisan-ai-runner`, `kisan-ai-builder`), per-secret Secret Manager bindings, Firestore Standard Native, and `$5` budget alerts.

### Zero-Cost Public Demo Fallback: Hugging Face Spaces (Docker SDK)
If GCP event credits expire before judging, the exact same [Dockerfile](Dockerfile) deploys at `$0` (no credit card required, automatic HTTPS for mobile mic & PWA, `2 vCPU / 16 GB RAM`) on Hugging Face Spaces using the Space front-matter template in [hf-spaces-README.example.md](hf-spaces-README.example.md) (`app_port: 8080`, `STORAGE_BACKEND=sqlite` for Judge Demo Mode; note ephemeral disk on restart).

## 8. Known Limitations & Honest Disclosure
- **Cloud Run & Live Firestore:** Ready in code (`Dockerfile`, `infra/setup.sh`, `FirestoreShopRepository`, `FirestoreAuthStateStore`) but deployment is paused due to `$5` event credit expiry uncertainty (`Dec 29, 2026, 03:42 AM IST`). Live/emulator Firestore transactions remain `NOT VERIFIED`.
- **Full 56-Case Live Eval & Physical Handset Audio:** Single live Telugu text & synthesized `te_IN` WAV audio tests passed (`2.26s` / `2.98s`); the full 56-case live suite, physical Android/iOS microphone testing, and real-shopkeeper pilot validation with my father in Sircilla (`user-validation-plan.md`) remain pending.
- **Model Note:** `gemini-helium` returned upstream `504 DEADLINE_EXCEEDED` at `20.1s` during preflight; `gemini-3.5-flash-lite` is configured as the fast default while `GEMINI_MODEL` remains configurable.

## 9. License
Licensed under the [Apache License, Version 2.0](LICENSE) — Copyright 2026 Gouthamraju Dyavanapelly. Third-party dependencies retain their respective MIT, BSD-3-Clause, ISC, and Apache-2.0 licenses.
