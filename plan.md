# Kisan AI — Architecture & Implementation Plan

**Sprint Window:** December 28–29, 2026 (Deadline: Dec 29, 11:59 PM IST)  
**Target Deployment:** Google Cloud Run (₹0 personal spend)  
**Scope:** General Telugu voice-powered business assistant for Bharat; father's tea powder business in Sircilla, Telangana configured as the default demonstration & validation pilot.

---

## 1. Technology Stack
- **Mobile-First Web UI:** React + Vite + TypeScript + Tailwind CSS (responsive, bilingual Telugu + English, `MediaRecorder` voice capture, text & manual fallback, catalog/profile manager).
- **Backend API:** Python 3.11 + FastAPI + Pydantic v2 + Uvicorn (`backend/app/`), serving `/api/*` and built `frontend/dist/` in a single container.
- **Gemini API:** Official `google-genai` Python SDK (`client.interactions.create`, `store=False`) with configurable `GEMINI_MODEL` (default `gemini-helium`, verified free-tier).
- **Storage Adapters:**
  - `STORAGE_BACKEND=sqlite` for zero-cost local development with safe schema/seed migration.
  - `STORAGE_BACKEND=firestore` for Google Cloud Firestore (Native mode) on Cloud Run with `@firestore.transactional` stock deduction and idempotency checks.

## 2. General Business Architecture (Scalable Without Rewrites)
- **Configurable Business Profile (`/api/business-profile`):** `shop_name`, `shop_name_te`, `business_type`, `location`, `owner_language`, `currency`. Defaults to the Sircilla Tea Powder Pilot (Demo) profile; editable by any shopkeeper without multi-tenant complexity.
- **Owner-Managed Product Catalog (`/api/inventory`):** Full add, edit, restock, and soft-deactivate/reactivate lifecycle with configurable `unit`, `supported_pack_sizes_g`, `supports_bulk`, `stock_qty`, `low_stock_threshold`, `unit_price_inr` (optional/never invented), and Telugu pronunciation aliases.
- **Deterministic Backend Packing & Inventory Engine:**
  - Retail tea powder packing: validates `250 g`, `500 g`, and `1000 g` (`1 kg`) divisibility and computes exact `packet_count` (e.g., `2 kg` in `250 g` → `8 × 250 g packs`).
  - Wholesale bulk orders: deducts `kg` directly when `supports_bulk=True` (rejected on discrete packet items like Green Tea Packets).
  - Product-specific units: Green Tea Packets tracked in `packet` units without inventing packet weights.
  - Duplicate confirmation protection: `client_request_id` idempotency guard blocks double-tap stock deductions (`409 Conflict`).

## 3. Default Pilot Catalog (Clearly Labeled Synthetic Demo Data)
1. `LAMSA_MIX_TEA` — Lamsa Mix Tea Powder (`లమ్సా మిక్స్ టీ పొడి`) • `kg` • `250g / 500g / 1kg` + Bulk
2. `REGULAR_TEA` — Regular Tea Powder (`రెగ్యులర్ టీ పొడి`) • `kg` • `250g / 500g / 1kg` + Bulk
3. `ELACHI_TEA` — Elachi Flavour Tea Powder (`యాలకుల ఫ్లేవర్ టీ పొడి`) • `kg` • `250g / 500g / 1kg` + Bulk
4. `CHOCOLATE_TEA` — Chocolate Flavour Tea Powder (`చాక్లెట్ ఫ్లేవర్ టీ పొడి`) • `kg` • `250g / 500g / 1kg` + Bulk
5. `BISCUIT_TEA` — Biscuit Flavour Tea Powder (`బిస్కెట్ ఫ్లేవర్ టీ పొడి`) • `kg` • `250g / 500g / 1kg` + Bulk
6. `GREEN_TEA_PACKETS` — Green Tea Packets (`గ్రీన్ టీ ప్యాకెట్లు`) • `packet` (no invented packet weight, no bulk)

## 4. Core MVP Workflow (Shortlisted PPT Alignment)
- **01 Speak:** Telugu / Tenglish / English voice capture + text & manual fallback.
- **02 Understand:** Live Gemini call grounded in active business profile & catalog; validates products, detects retail vs wholesale, flags unsupported items or ambiguous flavours/pack sizes for clarification.
- **03 Confirm:** Bilingual review card with inline edits, deterministic packet-count preview, stock warnings, Telugu TTS readback, and edit/time-to-confirm telemetry.
- **04 Act:** Transactional stock deduction + Live Packing Board (`Pending` → `Packing` → `Ready` → `Dispatched`) + Stock View + Metrics Bar.

## 5. Testing, Security & Cloud Run Deployment
- **Automated Tests (`pytest`):** Covers pilot catalog integrity, business profile & product CRUD/deactivation, flavour prompt grounding, `250g/500g/1kg` & Green Tea packing math, bulk wholesale orders, atomic inventory deduction, duplicate confirmation blocking, unsupported item clarification, and safe legacy seed migration. Uses explicitly labeled test doubles for Gemini in pytest only.
- **Security:** Zero hardcoded keys; `.env` gitignored; Secret Manager on Cloud Run; least-privilege Firestore access.
- **Cloud Run Deployment:** Multi-stage `Dockerfile` ready for `gcloud run deploy --source .` once organizer-provided GCP credits are active.
