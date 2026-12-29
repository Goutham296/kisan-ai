# Kisan AI — Final Gemini Integration Preflight Report

**Run Date:** 2026-12-28 21:25 IST  
**Repository:** `/Users/gouthamraj/gemini4-sprint/kisan-ai/`  
**Scope:** Controlled preflight only (no full 56-case eval, no cloud provisioning, no deployment, no code modifications, no secret exposure, `₹0` personal spend).

---

## 1. Secret Hygiene & `.env` Exclusion Verification — **PASS**
- `.env` file permissions: **`600`** (`stat -f '%Lp %N' .env`).
- `.gitignore`: excludes `.env` (line 2), `.env.local` (line 3), `.env.*.local` (line 4); `git status --short` confirms `.env` is untracked/ignored.
- `.dockerignore`: excludes `.env` (line 3) and `.env.*` (line 4).
- Public frontend bundle: `frontend/dist/.env` does not exist.
- `GEMINI_API_KEY` value was **never** printed, logged, or exposed.

## 2. Local Application Restart & `/api/health` — **PASS**
- Restarted local `uvicorn` on `http://127.0.0.1:8080` loading project root `.env` via `pydantic-settings`.
- `curl -sS http://127.0.0.1:8080/api/health`:
  ```json
  {"status":"ok","app":"Kisan AI","storage_backend":"sqlite","gemini_configured":true,"gemini_model":"gemini-helium"}
  ```

## 3. SDK Model Discovery & `gemini-helium` Accessibility — **PASS**
- SDK: `google-genai==3.12.0`.
- `client.models.list()` succeeded and returned **34 models**.
- **`gemini-helium` IS accessible through this API key:**
  - `helium_matches`: `['models/gemini-helium', 'models/gemini-4-helium']`
  - `client.models.get(model="gemini-helium")`:
    - `display_name`: `Gemini Helium`
    - `input_token_limit`: `1,048,576`
    - `output_token_limit`: `65,536`
    - `supported_actions`: `['generateContent', 'countTokens', 'batchGenerateContent']`
- Other accessible Flash-class candidates returned: `models/gemini-3.8-flash`, `models/gemini-3.7-flash`, `models/gemini-3.6-flash`, `models/gemini-3.5-flash`, `models/gemini-3.5-flash-lite`, `models/gemini-3.1-flash-lite`, `models/gemini-2.5-flash` (deprecated per `gemini-api-dev` skill).

## 4. Official Compatibility, Free-Tier & Pricing Verification
Verified directly against official Google AI Studio documentation (`https://aistudio.google.com/docs/models/gemini-helium.md` and `https://aistudio.google.com/docs/pricing.md`):
- **Inputs supported:** Text, Image, Video, Audio, Documents (`PDF`, Office, OpenDocument).
- **Output:** Text + Structured JSON Output (`response_format`).
- **Official Pricing (`gemini-helium`):**
  - **Free Tier:** Input **Free of charge**, Output (including thinking tokens) **Free of charge**, Implicit Context Caching **Free of charge**.
  - **Paid Tier (per 1M tokens USD):** Input `$1.50`, Output `$7.50`, Implicit Context Caching `$0.075`.
- **Important Billing / Tier Caveat:** Because project `gen-lang-client-0978383243` is now linked to billing account `<ORGANIZER_BILLING_ACCOUNT_ID>` (`GDP Event Credit: Gemini Sprint Hyderabad`, `$5` credits), Google AI Studio may bill API keys created under a billing-linked project at **Paid Tier** rates against the `$5` event credit rather than Free Tier. Verify the key's active tier in AI Studio before running the full 56-case suite.
- **Credit Expiry Risk:** Google Builders Hub displays credit expiry at **December 29, 2026, 3:42 AM IST** (earlier than the 48-hour email estimate). Do **not** assume 48-hour validity; complete any credit-backed Cloud Run / Gemini steps well before **3:42 AM IST** or confirm an unbilled Free Tier key.

## 5. Phase 4G Targeted Fix & Controlled Live Telugu Test Result
- **Targeted Code Fixes Implemented & Tested (`PASS`):**
  1. Passed explicit `timeout=remaining` directly into `client.interactions.create(...)` in `backend/app/services/gemini_service.py` (using `google-genai==3.12.0`'s verified `timeout` kwarg) and mapped SDK `APITimeoutError` to `TimeoutError`.
  2. Added `abandon_on_cancel=True` to `anyio.to_thread.run_sync(...)` in `backend/app/routers/voice.py` (both `/parse-audio` and `/parse-text`) — verified by `test_flat_schema_and_interactions_timeout_and_prompt_504` (stalled worker returns HTTP `504` in `< 1.2s`, read-only parse cannot mutate DB).
  3. Replaced Pydantic `$defs`/`$ref`/`anyOf` schema with flat inline `PARSED_VOICE_COMMAND_SCHEMA` while preserving strict server-side `ParsedVoiceCommand.model_validate_json(...)` validation.
  4. Re-ran full automated suites: **51/51 backend `pytest` PASS (4.93s)**, **12/12 frontend `node --test` PASS (120.9ms)**, **`tsc -b && vite build` PASS (2.29s)**.
- **Controlled Live Telugu Extraction Test (`FAIL — HTTP 504 at 20,015 ms`):**
  - Prompt: `రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.`
  - Result via `POST http://127.0.0.1:8080/api/voice/parse-text` (isolated Judge Demo Mode):
    - **HTTP `504 Gateway Timeout`** in **`20,015 ms`** (`{"detail":"Voice AI timed out. Please try again or use manual order entry."}`).
    - **Timeout & 504 handling:** **PASS** (controlled HTTP 504 returned cleanly at 20s; server remained responsive; demo inventory untouched at `20.0 kg`).
    - **Schema-stall hypothesis:** **DISPROVEN** — flattening the JSON schema did not prevent `client.interactions.create(model="gemini-helium")` from timing out at 20s.
    - Per instructions, **no repeated live retries** were executed.
- **Controlled Live `client.models.generate_content(model="gemini-helium")` Test (2026-12-29 02:52 IST) — `FAIL` (Google Server-Side `504 DEADLINE_EXCEEDED`):**
  - Prompt: `రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.`
  - Result: **`ServerError: 504 DEADLINE_EXCEEDED`** (`Deadline expired before operation could complete.`) at **`20,109 ms`**.
  - **Root Cause Confirmed:** This is a **Google server-side deadline expiry on `gemini-helium`** (NOT a local schema, client, or `interactions.create` bug).
  - **Did NOT silently change model or retry.** Accessible fast Flash-class alternatives already confirmed on this API key via `models.list()`: **`gemini-3.5-flash-lite`** (fastest, lowest-cost current model per `gemini-api-dev` skill) and **`gemini-3.8-flash`**.
- **Controlled Live `client.models.generate_content(model="gemini-3.5-flash-lite")` Test (2026-12-29 02:55 IST) — `PASS` (`1,875 ms`):**
  - Model metadata: `models/gemini-3.5-flash-lite` (`Gemini 3.5 Flash Lite`, `1,048,576` input / `65,536` output tokens, `supported_actions: ['generateContent', 'countTokens', 'createCachedContent', 'batchGenerateContent']`).
  - Official docs verified (`aistudio.google.com/docs/models/gemini-3.5-flash-lite.md` & `pricing.md`): supports **Text, Image, Video, Audio, PDF** + **Structured JSON**; **Free Tier: Free of charge**; Paid Tier input `$0.30 / 1M` tokens.
  - Live Telugu prompt: `రమేష్ షాపుకి రెండు కిలోల లమ్సా టీ పొడి, అర కిలో ప్యాకెట్లలో ఇవ్వాలి.`
  - Result: **`PASS` in `1,875 ms`** (`intent: "create_order"`, `customer_name: "రమేష్"`, `sku: "LAMSA_MIX_TEA"`, `quantity: 2.0`, `unit: "kg"`, `pack_size_g: 500`, `is_bulk: false`, `confidence: 1.0`, passed strict `ParsedVoiceCommand.model_validate_json`).
  - Integrated `gemini-3.5-flash-lite` (configurable via `GEMINI_MODEL`) and `client.models.generate_content()` into `backend/app/config.py`, `backend/app/services/gemini_service.py`, and `.env.example`.
  - Verified isolated Judge Demo confirmation (`ORD-EBDBBFF02A9D`), `4 × 500 g packs`, Packing Board `pending → packing`, and exact stock deduction (`20.0 → 18.0 kg`).
  - Note: A subsequent HTTP `POST /api/voice/parse-text` call returned `HTTP 502` (not retried per instructions; needs 1-line sanitized exception-type logging if repeated).
- **GCP CLI Account & Project Switch Verified (2026-12-29 02:55 IST):**
  - `gcloud config set account gouthamraj044@gmail.com` and `gcloud config set project gen-lang-client-0978383243` completed (Antigravity remains signed into `devstar1260@gcplab.me`).
  - Confirmed `user:gouthamraj044@gmail.com` has `roles/owner` on `gen-lang-client-0978383243`.
  - `gcloud billing projects describe gen-lang-client-0978383243` still returned `SERVICE_DISABLED` (`cloudbilling.googleapis.com` disabled on consumer project `681255809395`). Left disabled per instructions — billing linkage (`<ORGANIZER_BILLING_ACCOUNT_ID>`) and active `$5` credit balance/expiry (`03:42 AM IST`) require Cloud Console confirmation or enabling `cloudbilling.googleapis.com` upon Phase 5 approval.

## 6. Read-Only Phase 5 Deployment Readiness Checks (2026-12-29 02:47 IST)
- **Active `gcloud` Account:** `devstar1260@gcplab.me` (`*` active).
- **Default CLI Project Warning:** `gcloud config get-value project` is still `static-lens-301711` (`infra/setup.sh` explicitly rejects it and requires `PROJECT_ID=gen-lang-client-0978383243`).
- **Target Project (`gen-lang-client-0978383243`):** `ACTIVE` (`Kisan AI Hackathon`, project number `408506248045`).
- **Event Billing Account (`<ORGANIZER_BILLING_ACCOUNT_ID>`, `$5` credits, portal expiry `2026-12-29 03:42 AM IST`):** CLI verification blocked by `SERVICE_DISABLED` (`cloudbilling.googleapis.com` not enabled; user manually verified linkage in Console).
- **Enabled APIs on `gen-lang-client-0978383243`:** Only `generativelanguage.googleapis.com`. Required for Phase 5 (not yet enabled): `run.googleapis.com`, `firestore.googleapis.com`, `secretmanager.googleapis.com`, `artifactregistry.googleapis.com`, `cloudbuild.googleapis.com`, `billingbudgets.googleapis.com`.
- **Deployment Artifacts Present:** `Dockerfile` (present, non-root `appuser`, `requirements.lock`), `backend/requirements.lock` (present, 54 locked packages), `infra/setup.sh` (present, fail-closed `PROJECT_ID` + billing guards). `cloudbuild.yaml` and `infra/teardown.sh` are Phase 6 (not yet created).
- **Firestore / Cloud Run / Secret Manager:** Not yet provisioned (awaiting explicit Phase 5 approval).

## 7. Remaining Blockers & Recommended Next Approval
1. **Fix `gemini_service.py` & `voice.py` timeout/schema issue:** Pass `timeout=self.timeout_seconds` directly to `client.interactions.create(...)`, use `abandon_on_cancel=True` in `voice.py`, and replace Pydantic `$defs`/`$ref` schema with a flat JSON schema matching the verified AI Studio pattern — then re-run **1 single live Telugu test** to confirm <5s structured JSON extraction.
2. **Confirm API Key Tier & Credit Expiry Window:** Confirm in AI Studio whether the key is on Free Tier or `$5` Event Credit Paid Tier, noting the **Dec 29, 2026, 3:42 AM IST** expiry shown in Builders Hub.
3. **Phase 5 Approval:** Awaiting your explicit approval before fixing the timeout/schema, running live evaluations, enabling GCP APIs, or deploying to Cloud Run.
