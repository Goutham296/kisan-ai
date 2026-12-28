# Kisan AI — Independent Review Reconciliation (Phase 4B)

**Reconciliation Date:** 2026-12-28  
**Baseline:** Independent Claude review checklists (`release-acceptance-checklist.md` & `production-security-checklist.md`).  
**Status Legend:** `PASS` | `FAIL` | `NOT VERIFIED` | `DEFERRED`

---

## Critical Findings (C1–C5)

| ID | Finding | Reproduction on Prior Code | Changed Files | Implemented Fix | Regression Test | Actual Result | Remaining Risk |
|---|---|---|---|---|---|---|---|
| **C1** | Static file path traversal | Confirmed: `serve_spa` used `frontend_dist / full_path` without `.resolve()` / containment check. | `backend/app/main.py` | Added `_resolve_safe_static_file()` rejecting `..`, `\`, `\x00`, and verifying `candidate.resolve(strict=True).is_relative_to(dist_root)` (blocks traversal & symlinks). | `test_c1_static_file_path_traversal_and_symlink_blocked` (6 parametrized vectors) + live `curl --path-as-is` | **PASS** (6/6 pytest + live `curl` returns SPA HTML only, never `README.md`) | Rotate keys if any prior unpatched build was ever publicly exposed (none was deployed). |
| **C2** | Multi-item order data loss | Confirmed: `ConfirmationCard.tsx` only read `parsed.items[0]`. | `frontend/src/components/ConfirmationCard.tsx` | Refactored to render, edit, add/remove, validate, and submit ALL `parsed.items[]` for both orders and restocks. | `test_c2_multi_item_order_saves_all_lines_and_rolls_back_on_partial_shortage` + `behavior.test.mjs` | **PASS** | Gemini may still omit a spoken item; owner must verify list before confirming. |
| **C3** | Ambiguous / unsupported commands creating orders | Confirmed: `UNKNOWN` fell back to `fallbackSku`; non-order intents showed Confirm button. | `frontend/src/components/ConfirmationCard.tsx` | Never preselects fallback SKU for `UNKNOWN`; non-mutation intents (`unknown`, `update_order_status`) render clarification notice with NO Confirm button; Confirm stays disabled until every line is valid. | `behavior.test.mjs` (`C2 & C3`) + `test_duplicate_confirmation_blocked_and_unsupported_products_flagged` | **PASS** | Model could still misclassify a supported SKU; owner confirmation remains mandatory. |
| **C4** | Stale confirmation state | Confirmed: `ConfirmationCard` kept state across consecutive proposals; late parse replies could overwrite newer proposals. | `frontend/src/App.tsx`, `frontend/src/components/ConfirmationCard.tsx` | Keyed `ConfirmationCard` by unique `proposal.id` (`key={proposal.id}`) and added monotonic `activeParseSeqRef` discarding out-of-order/post-logout replies. | `behavior.test.mjs` (`C4 & N4`) | **PASS** | Unconfirmed proposal A is discarded when proposal B arrives. |
| **C5** | Unauthorized owner account initialization | Confirmed: `create_app()` allowed startup in `APP_ENV=production` without `OWNER_PIN_HASH` / `SESSION_SIGNING_KEY`. | `backend/app/main.py`, `backend/app/config.py`, `backend/app/services/auth_service.py`, `Dockerfile` | Added `_validate_production_secrets()` refusing startup without `OWNER_PIN_HASH` and ≥32-char `SESSION_SIGNING_KEY`; disabled `setup-pin` (`403`) and `/docs` (`404`) in `production`. | `test_c5_production_refuses_startup_without_required_secrets`, `test_public_first_time_pin_setup_blocked_in_production` | **PASS** | Single shared 6-digit PIN; manual PIN rotation via Secret Manager. |

---

## High-Severity Findings (H1–H8, N1–N2)

| ID | Finding | Reproduction | Changed Files | Implemented Fix | Regression Test | Actual Result | Remaining Risk |
|---|---|---|---|---|---|---|---|
| **H1** | Invalid order status transitions | Confirmed: `pending → dispatched` and backward jumps were allowed. | `backend/app/repositories/base.py`, `sqlite_repo.py`, `firestore_repo.py`, `routers/orders.py` | Enforced strict forward-only `VALID_NEXT_ORDER_STATUS` (`pending→packing→ready→dispatched`) atomically inside transactions (`409` on invalid jumps or edits after `cancelled`/`dispatched`). | `test_h1_strict_forward_order_status_transitions` | **PASS** (SQLite) / **NOT VERIFIED** (Firestore emulator not run) | No undo for accidental status tap. |
| **H2** | Duplicate-SKU stock restoration | Confirmed in `firestore_repo.py` loop reading pre-update snapshot twice. | `backend/app/repositories/sqlite_repo.py`, `firestore_repo.py` | Aggregated `restore_by_sku[sku] += qty` BEFORE reading/updating each SKU once inside the transaction. | `test_h2_duplicate_sku_order_cancel_restores_full_sum_once` | **PASS** (SQLite) / **NOT VERIFIED** (Firestore emulator/DB not run — cloud paused) | Must run against Firestore emulator or test DB before Phase 5 public launch. |
| **H3** | PIN rate-limit bypass | Confirmed: `X-Forwarded-For` spoofing bypassed per-IP limit. | `backend/app/routers/auth.py`, `auth_service.py` | Removed untrusted `X-Forwarded-For` trust + added persistent `__global_owner_pin__` SQLite lockout bucket. | `test_xff_header_spoofing_cannot_bypass_global_pin_rate_limit`, `test_persistent_brute_force_rate_limiting_on_owner_pin` | **PASS** | Global lockout could temporarily lock owner during an attack. |
| **H4** | Gemini quota abuse | Confirmed: looping demo logins created fresh sessions and bypassed per-session cap. | `backend/app/services/auth_service.py`, `config.py`, `routers/voice.py` | Enforced 3 limits before Gemini call: per-session (`20/min`), per-client (`30/min`), and persistent global daily cap (`200/day`). | `test_h4_demo_login_loop_cannot_bypass_gemini_rate_limit` | **PASS** | Distributed caller could exhaust daily cap; manual entry stays available. |
| **H5** | Blocking Gemini requests | Confirmed: synchronous Gemini call ran on FastAPI async event loop. | `backend/app/routers/voice.py` | Offloaded Gemini calls via `await anyio.to_thread.run_sync(...)` wrapped in `anyio.fail_after(gemini_timeout_seconds)` + chunked bounded audio upload. | `test_h5_slow_gemini_call_does_not_block_health_endpoint` | **PASS** | Live latency benchmarks pending `GEMINI_API_KEY`. |
| **H6** | Product price & stock editing | Confirmed: UI had Add/Deactivate only, no Edit form. | `frontend/src/components/CatalogManager.tsx` | Added inline **Edit** form (Telugu name, price ₹, stock qty) with bounded validation and Telugu error messages; partial transactional updates in `firestore_repo.py`. | `test_business_profile_and_owner_managed_product_configuration` + `vite build` | **PASS** | No stock audit history table yet. |
| **H7** | Telugu localization | Confirmed: some error/form strings remained English in Telugu mode. | `frontend/src/i18n/translations.ts`, `CatalogManager.tsx`, `ConfirmationCard.tsx`, `App.tsx` | Localized placeholders, aria-labels, packing summaries, validation & error messages in Telugu mode. | `frontend/tests/i18n.test.mjs` (3/3) | **PASS** | TTS Telugu voice availability varies by handset OS. |
| **H8** | Extraction accuracy metric | Confirmed: showed `100%` with 0 AI orders; missed `order_type`/`notes` edits. | `sqlite_repo.py`, `firestore_repo.py`, `schemas.py`, `MetricsBar.tsx`, `ConfirmationCard.tsx` | Returns `None` (`"—"`) when 0 AI orders exist, displays sample size `(n=...)`, and tracks `order_type`/`notes` edits. | `test_h8_and_m5_metrics_accuracy_and_clean_owner_seed` | **PASS** | Excludes rejected proposals. |
| **N1** | Duplicate restocking | Confirmed: `RestockRequest` had no idempotency key. | `schemas.py`, `base.py`, `sqlite_repo.py`, `firestore_repo.py`, `routers/inventory.py`, `api/client.ts` | Added `client_request_id` (validated regex, no `/`) + transactional `restock_idempotency` table/collection (`409` on replay). | `test_n1_duplicate_restock_blocked_while_intentional_second_restock_succeeds` | **PASS** (SQLite) / **NOT VERIFIED** (Firestore) | Two intentional restocks work with distinct keys. |
| **N2** | Incorrect spoken stock | Confirmed: `StockEnquiryCard` showed/spoke model `confirmation_te`. | `frontend/src/components/StockEnquiryCard.tsx` | Generated displayed summary and Telugu TTS readback strictly from verified DB `stock_enquiry_items`. | `behavior.test.mjs` (`N2`) | **PASS** | Wrong SKU match by model still possible. |

---

## Medium, Low & Additional Scenarios (N3–N7, M1–M7, L1–L6)

| ID | Summary | Status | Evidence / Notes |
|---|---|---|---|
| **N3 & N6** | Mic cleanup on unmount + double-tap guard | **PASS** | `streamRef` track cleanup on unmount + `startingMicRef` lock in `VoiceRecorder.tsx`; verified in `behavior.test.mjs`. |
| **N4** | Late parse reply after logout/role switch | **PASS** | `activeParseSeqRef` incremented on logout and new parse in `App.tsx`. |
| **N5** | Session expires during draft | **DEFERRED** (Owner: Gouthamraju) | Expired cookie returns `401` with no write (tested); preserving form draft across login screen deferred to post-sprint polish. |
| **N7** | Extreme numbers (`1e309`, `0.0004`) | **PASS** | Pydantic `allow_inf_nan=False`, `ge=0.01`, `le=100_000.0`; verified in `test_n7_extreme_numbers_and_m3_decimal_weight_unit`. |
| **M1 & M2** | Default pack size & retry idempotency | **PASS** | Auto-selects dividing pack size; manual order rotates `client_request_id` only after save. |
| **M3** | Decimal weight products without pack sizes | **PASS** | `DECIMAL_WEIGHT_UNITS` accepts `1.5 KG` while rejecting `2.5` packets; verified in `test_n7_extreme_numbers_and_m3_decimal_weight_unit`. |
| **M4** | Firestore partial transactional product update | **NOT VERIFIED** (Cloud paused) | Code fixed (`transaction.update(doc_ref, changes)`); requires Firestore emulator/test DB in Phase 5. |
| **M5** | No demo orders seeded in owner DB | **PASS** | `seed_if_empty(seed_demo_orders=False)` for owner DB; `True` for demo DB (`test_h8_and_m5_metrics_accuracy_and_clean_owner_seed`). |
| **M6** | Telugu fractions (`ఒకటిన్నర`, `ముప్పావు`) | **NOT VERIFIED** (Live key blocked) | Prompt updated in `gemini_service.py`; live evaluation blocked on `GEMINI_API_KEY`. |
| **L1** | Longer unique order IDs | **PASS** | Upgraded to 12-hex-char `ORD-<12 HEX>`. |
| **L2** | Logout token revocation | **PASS** | Persistent `revoked_sessions` table; verified in `test_l2_logout_revokes_replayed_session_cookie`. |
| **L3** | No raw provider errors in responses | **PASS** | Generic sanitized HTTP `502`/`504` responses in `voice.py`. |
| **L4** | Non-root Docker user | **PASS** | `Dockerfile` runs as `USER appuser`. |
| **L5** | Pinned Python lockfile | **PASS** | Generated `backend/requirements.lock` (54 locked packages) and updated `Dockerfile` to install from it. |
| **L6** | Ignore `*.tsbuildinfo` | **PASS** | Added `*.tsbuildinfo` to `.gitignore`. |

---

## Cloud & Production Security Checklist Sign-Off
- **Phase 4D Independent Baseline QA Suite (`test_independent_baseline.py`):** **6/6 `PASS`** (upgraded from 1 passed / 5 failed on Phase 3 snapshot; see `independent-regression-verification.md`).
- **Phase 4E Final Release Hardening (`test_phase4e_hardening.py`):** **9/9 `PASS`** — resolved `P0-3` (SDK HTTP timeout + retry deadline), `P0-2` (Firestore `AuthStateStore` durability; unit-tested with fake client, live/emulator `NOT VERIFIED`), `P1-1` (shared proxy IP session rate limiting), `P1-2` (bounded LRU + TTL demo sessions), `P1-3` (iOS Safari `audio/m4a` & `audio/x-m4a` normalization), and `P2-1` (`infra/setup.sh` fail-closed `PROJECT_ID` & billing guards). See `phase4e-release-hardening-report.md`.
- **Cloud Run, Firestore live/emulator, Secret Manager, Budget Alerts:** **`NOT APPLICABLE (not deployed)`** — cloud provisioning is paused pending organizer funding & deployment authorization (`₹0` personal spend).
- **Live Gemini 56-case Evaluation & Recorded Audio (`P0-1`):** **`BLOCKED` / `NOT VERIFIED`** — awaiting authorized `GEMINI_API_KEY` (no mock results substituted).
