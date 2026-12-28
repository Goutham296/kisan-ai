# Kisan AI — Architecture & Engineering Decisions

## D1. Build Type: Web App with Gemini Features (Not Autonomous ADK Agent)
- **Decision:** Build a deterministic FastAPI + React web app using Gemini for multimodal Telugu/Tenglish audio & text extraction and stock enquiries, rather than an autonomous multi-step ADK agent.
- **Trade-off:** Trades autonomous tool chaining for strict safety, deterministic packing/inventory arithmetic, lower latency, and mandatory owner confirmation (**Speak → Understand → Confirm → Act**).

## D2. General Shopkeeper Architecture with Tea Powder Pilot
- **Decision:** Model `business_profile` and owner-managed `inventory` (add/edit/deactivate/reactivate, configurable units, prices, pack sizes, bulk flag) as first-class data, seeding father's 6-product Sircilla tea powder shop only as the default demo profile.
- **Trade-off:** Slightly more schema and UI surface than a hardcoded tea app, but allows any Bharat shopkeeper to adopt Kisan AI without code changes or premature multi-tenant ERP complexity.

## D3. Honest Pricing & Synthetic Demo Labeling
- **Decision:** Leave `unit_price_inr` as `None` on seeded demo products and tag seeded stock/orders with `is_demo_data = true` (`DEMO` UI badges).
- **Trade-off:** Order totals display "Price unset" until configured by the owner, avoiding fabricated business data.

## D4. Dual Storage Adapter (SQLite Local, Firestore Native Production)
- **Decision:** Abstract storage behind `ShopRepository` with `SQLiteShopRepository` for zero-cost local development and `FirestoreShopRepository` (Standard Native mode in `asia-south1`, no PITR) for Cloud Run production.
- **Trade-off:** Requires keeping both adapters synchronized, but allows full local development and automated testing without waiting on GCP billing.

## D5. Owner Authentication (6-Digit PIN + Per-Judge Isolated Demo Sessions)
- **Decision:** Use a 6-digit owner PIN (PBKDF2-HMAC-SHA256 hashed, never hardcoded, stored in Secret Manager `OWNER_PIN_HASH`) with HTTP-only session cookies, CSRF double-submit protection, spoof-resistant persistent global + per-IP brute-force rate limiting, session expiration, and logout. Disable public first-time PIN setup when `APP_ENV=production` (`Dockerfile`). Give each Judge Demo session a signed `demo_session_id` backed by its own isolated SQLite demo DB so judges never contaminate real data or each other's demos.
- **Trade-off:** Simpler for a Telugu-speaking shopkeeper than full OAuth/Firebase Auth while protecting real business records on a public Cloud Run URL. Note: on multi-instance Cloud Run, sticky routing or `max-instances=1` (or Firestore demo subcollections) is needed for cross-request per-judge demo persistence.

## D6. Least-Privilege GCP IAM & Per-Secret Access
- **Decision:** Create dedicated `kisan-ai-runner` (Cloud Run) and `kisan-ai-builder` (Cloud Build) service accounts instead of using the default Compute Engine SA or `Owner` role. Scope `roles/secretmanager.secretAccessor` individually to `GEMINI_API_KEY`, `OWNER_PIN_HASH`, and `SESSION_SIGNING_KEY`.
- **Trade-off:** Slightly more `infra/setup.sh` lines, significantly smaller blast radius.

## D7. Single-Container Cloud Run Deployment in `asia-south1`
- **Decision:** Serve the built React SPA (`frontend/dist/`) and FastAPI `/api/*` from a single Cloud Run container (`min-instances=0`, `max-instances=2`, `512Mi`) in `asia-south1` (Mumbai).
- **Trade-off:** Couples frontend and backend deploys, but provides one HTTPS URL (required for mobile mic access), zero CORS complexity, and $0.00 estimated monthly cost under Always Free tiers.

## D8. Durable Firestore AuthStateStore & Bounded LRU Judge Demo Sessions (Phase 4E)
- **Decision:** Abstract auth state (`auth_config`, `auth_rate_limits`, `revoked_sessions`, `voice_daily_usage`) behind `AuthStateStore` so `STORAGE_BACKEND=firestore` persists revocations, PIN lockouts, and daily Gemini caps in Firestore rather than ephemeral container SQLite. Bound local/demo SQLite sessions with an LRU `OrderedDict` (`max_demo_sessions=50`, `demo_session_ttl_seconds=3600`) and automatic `.db`/WAL cleanup.
- **Trade-off:** Avoids relying solely on `--max-instances=1` for auth durability and prevents unbounded disk growth from repeated judge demo logins, while keeping local zero-cost SQLite development unchanged.

## D9. SDK-Level HTTP Timeout & Fail-Closed Infrastructure Bootstrap (Phase 4E)
- **Decision:** Pass `http_options={"timeout": int(timeout_seconds * 1000)}` directly to `genai.Client` alongside wall-clock retry deadline enforcement, and harden `infra/setup.sh` to require an explicit authorized `PROJECT_ID` (rejecting `static-lens-301711`) and verified `billingEnabled == True` before enabling any APIs.
- **Trade-off:** Prevents hung worker threads on stalled upstream sockets and eliminates accidental personal-project or unverified-billing provisioning.

## D10. Stitch Design System via Local Tailwind + Safe App-Shell-Only PWA (Phase 4F)
- **Decision:** Integrate the Stitch Kisan AI emerald (`#003930` / `#0B2528`) and warm ivory (`#F8FAF7`) design system directly into the local Vite + Tailwind CSS build (never runtime Tailwind CDN) and add an installable PWA (`manifest.webmanifest`, 192/512/maskable PNG icons, `sw.js`, `PwaStatusBar`) that strictly excludes `/api/*` and non-GET requests from Service Worker caching.
- **Trade-off:** Avoids building separate native Android/iOS apps and avoids stale/leaked private customer or inventory data in offline caches, while keeping the gzipped bundle lightweight (`69.10 kB` JS, `4.83 kB` CSS) and ready for mobile installation once deployed on HTTPS Cloud Run.

## D11. Live Gemini Model & API Method: `gemini-3.5-flash-lite` via `client.models.generate_content()` (Phase 4G)
- **Decision:** Configure `gemini-3.5-flash-lite` (configurable via `GEMINI_MODEL`) using `client.models.generate_content()` with flat inline `PARSED_VOICE_COMMAND_SCHEMA` and strict server-side `ParsedVoiceCommand.model_validate_json()` validation, after live preflight showed `gemini-helium` returning Google server-side `504 DEADLINE_EXCEEDED` at `20,109 ms` while `gemini-3.5-flash-lite` returned valid structured Telugu JSON in **`1,875 ms`**.
- **Trade-off:** Uses the fastest free-tier-eligible multimodal model (Text + Audio + Structured JSON; Free Tier `$0`, Paid Tier `$0.30/1M` input tokens — 5× cheaper than `gemini-helium`) while keeping `GEMINI_MODEL` fully configurable via environment variable.
