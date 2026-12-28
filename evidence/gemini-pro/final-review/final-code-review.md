# Kisan AI — Final Independent Engineering Review

- **Project:** Kisan AI (Telugu voice-powered business assistant for Sircilla tea shop pilot)
- **Competition:** Gemini 4 Sprints Hyderabad Edition — Open Innovation: AI for India
- **Review Stage:** Phase 4C/4D Independent Code Review (Static Analysis)
- **Snapshot Reviewed:** `kisan-ai-phase4c-review.zip` (109 entries extracted and inspected)
- **Execution Status Disclosure:** All findings below are based on **static source-code inspection** of the extracted archive. Live Gemini API calls, recorded Telugu audio tests, Firestore runtime verification, and Cloud Run deployment were **not** executed during this review. Test pass counts quoted from the project status (41 backend tests, 7 frontend checks, 6 independent regression tests, 10/10 external AI Studio text tests, frontend production build) are acknowledged from archived reports and were not re-executed here.

---

## Executive Summary

Kisan AI has a clean, well-structured MVP architecture: a React/TypeScript mobile-first frontend paired with a FastAPI backend, repository abstraction supporting SQLite (local/demo) and Firestore (production), strict Pydantic structured output schemas, CSRF-protected cookie sessions, and a non-root multi-stage Cloud Run Dockerfile.

However, **static inspection identified three P0 release blockers** that should be fixed before Cloud Run deployment and live Gemini evaluation (deadline: **December 29, 2026, 11:59 PM IST**):

1. **P0-1: Fragile/unverified default Gemini model name (`gemini-helium`) and Interactions API assumption** in `backend/app/config.py:16` and `backend/app/services/gemini_service.py:108,146,194`.
2. **P0-2: Unverified/ephemeral SQLite auth state in Cloud Run production** (`backend/app/main.py:76-79` and `backend/app/services/auth_service.py:74-103`) — revoked sessions, PIN rate-limit buckets, and daily voice usage counters are stored in local SQLite inside the container, which resets on scale-to-zero or container restart and diverges across instances.
3. **P0-3: Synchronous Gemini retry loop inside `anyio.to_thread.run_sync` without SDK-level timeout** (`backend/app/routers/voice.py:105-108,148-151` and `backend/app/services/gemini_service.py:36-50,129`) — `anyio.fail_after` cancels the async waiter but cannot terminate the blocked worker thread holding a Gemini HTTP request.

All previously reproduced bugs from earlier Claude reviews that are documented as resolved in `bug-fix-report.md` and `independent-review-reconciliation.md` (path traversal in static serving, missing production secrets check, missing CSRF double-submit check, public PIN setup in production, demo DB seeding into real DB) were verified in code and are **not repeated** as open defects.

---

## Detailed Findings

### P0 — Release Blockers

#### P0-1: Unverified Default Model Alias (`gemini-helium`) & Interactions API Coupling
- **Location:** `backend/app/config.py:16`, `backend/app/services/gemini_service.py:108-112`, `backend/app/services/gemini_service.py:146-172`, `backend/app/services/gemini_service.py:194-212`
- **Code Evidence:**
  ```python
  gemini_model: str = "gemini-helium"

```

```python
interaction = _run_with_transient_retry(
    lambda: client.interactions.create(
        model=self.model,
        ...
        generation_config={"thinking_level": "low"},
        response_format={...},
        store=False,
    )
)
parsed = ParsedVoiceCommand.model_validate_json(interaction.output_text)

```

* **Severity:** **P0 (Release Blocker)**
* **Analysis:** `backend/requirements.lock:15` pins `google-genai==3.12.0`. Even if `gemini-helium` is an internal or preview alias in the organizer environment, hardcoding it as the sole default without verifying availability via the live API key in `asia-south1` / AI Studio risks immediate HTTP 404/400 failures during live demo or evaluation.
* **Recommended Fix:** Verify the exact model ID supported by the authorized `GEMINI_API_KEY` before deployment (and set `GEMINI_MODEL` explicitly in Cloud Run env vars). Confirm that `client.interactions.create` and `interaction.output_text` match the installed `google-genai==3.12.0` SDK surface in a single live smoke test before Phase 5 deployment.
* **Regression Test:** Add a live smoke test script (gated behind `RUN_LIVE_GEMINI=1`) that calls both `parse_text` and `parse_audio` against one Telugu utterance and asserts `ParsedVoiceCommand` validation succeeds with latency recorded.
* **Estimated Effort:** 20–30 minutes (verification + env config).

#### P0-2: Container-Local SQLite Used for Auth State in Cloud Run Production

* **Location:** `backend/app/main.py:76-79`, `backend/app/services/auth_service.py:65-79,80-102`
* **Code Evidence:**
```python
app_auth = auth_service or AuthService(
    settings=app_settings,
    auth_db_path=app_settings.sqlite_db_path,
)

```


* **Severity:** **P0 (Release Blocker for multi-instance / restart persistence)**
* **Analysis:** While `main.py:22-26` switches business data (`repo`) to `FirestoreShopRepository` when `STORAGE_BACKEND=firestore`, `AuthService` always initializes a local SQLite database at `settings.sqlite_db_path` for `auth_rate_limits`, `revoked_sessions`, and `voice_daily_usage`. On Cloud Run, local container storage is ephemeral: container restarts clear revoked sessions and reset the daily Gemini call cap (`voice_daily_limit: 200`), and concurrent instances do not share rate-limit counters.
* **Recommended Fix:** For a single-instance hackathon demo, explicitly deploy Cloud Run with `--max-instances=1` and document that ephemeral auth resets on restart; for production durability, persist `revoked_sessions`, `auth_rate_limits`, and `voice_daily_usage` in Firestore when `STORAGE_BACKEND=firestore`.
* **Regression Test:** Verify with a simulated restart (new `AuthService` instance against the same backend) that revoked session tokens still return `401` and `voice_daily_usage` persists.
* **Estimated Effort:** 10 minutes (Cloud Run `--max-instances=1` mitigation) or 2–3 hours (Firestore auth store).

#### P0-3: No SDK-Level HTTP Timeout on `genai.Client`

* **Location:** `backend/app/services/gemini_service.py:129`, `backend/app/routers/voice.py:105-108,148-151`
* **Code Evidence:**
```python
self._client = genai.Client(api_key=self.api_key)

```


```python
with anyio.fail_after(settings.gemini_timeout_seconds):
    parsed, latency_ms = await anyio.to_thread.run_sync(
        parser.parse_audio, audio_bytes, mime_type, profile, inventory
    )

```


* **Severity:** **P0 (Release Blocker for reliability under slow/hung Gemini calls)**
* **Analysis:** `anyio.fail_after` cancels the async coroutine after `20.0s`, returning HTTP 504 to the user, but the underlying worker thread running `client.interactions.create(...)` cannot be killed in Python. Under slow network or Gemini stalls, hung threads accumulate in FastAPI's threadpool and can exhaust concurrency.
* **Recommended Fix:** Pass an explicit HTTP timeout (matching `gemini_timeout_seconds`, e.g., via `http_options={"timeout": int(timeout_seconds * 1000)}` or client config supported by `google-genai==3.12.0`) directly into `genai.Client(...)`.
* **Regression Test:** Unit test with a mocked slow client confirming timeout configuration is passed to `genai.Client` and HTTP 504 is returned within budget.
* **Estimated Effort:** 15–20 minutes.

---

### P1 — High-Impact Improvements

#### P1-1: Voice Rate Limit Uses Unchecked `request.client.host` Behind Cloud Run Proxy

* **Location:** `backend/app/routers/voice.py:49-50,94,137`
* **Code Evidence:**
```python
def _client_key(request: Request) -> str:
    return request.client.host if request.client else "unknown"

```


* **Severity:** **P1 (High-Impact)**
* **Analysis:** On Cloud Run, `request.client.host` is the load balancer / proxy IP, so all concurrent users/judges share the same per-client voice rate-limit bucket (`voice_client_rate_limit_per_minute: 30`), alongside the global daily cap. The code already pairs this with `session.session_id`, which mitigates single-session abuse, but a demo surge could hit the shared proxy bucket.
* **Recommended Fix:** Key the per-client voice rate limit primarily on `session.session_id` (and optionally the last trusted hop of `X-Forwarded-For` when running on Cloud Run).
* **Regression Test:** Simulate two distinct `session_id` values sharing the same `request.client.host` and confirm one exhausting its per-minute limit does not block the other.
* **Estimated Effort:** 20 minutes.

#### P1-2: Unbounded In-Memory `demo_repos` Cache in `app.state`

* **Location:** `backend/app/dependencies.py:71-84`
* **Code Evidence:**
```python
demo_cache: dict[str, ShopRepository] = request.app.state.demo_repos
if safe_id not in demo_cache:
    ...
    repo = SQLiteShopRepository(db_path=str(demo_dir / f"demo_{safe_id}.db"))
    demo_cache[safe_id] = repo

```


* **Severity:** **P1 (High-Impact)**
* **Analysis:** Every new Judge Demo Mode session creates a new SQLite file on disk and holds a repository instance in `app.state.demo_repos` without eviction or TTL. Over a long sprint demo window with many judge reloads, open file descriptors and disk usage grow monotonically.
* **Recommended Fix:** Bound `demo_cache` with a simple LRU/max-size cap (e.g., 50 active demo sessions) and prune expired demo `.db` files on startup or periodically.
* **Regression Test:** Create >max demo sessions in a unit test and assert cache length stays bounded and old entries are evicted safely.
* **Estimated Effort:** 30 minutes.

#### P1-3: Missing `audio/m4a` / `audio/x-m4a` Normalization for iOS Safari Voice Clips

* **Location:** `backend/app/routers/voice.py:27-37,40-46`
* **Code Evidence:**
```python
ALLOWED_AUDIO_MIME_PREFIXES = (
    "audio/webm", "audio/ogg", "audio/wav", "audio/x-wav",
    "audio/mp3", "audio/mpeg", "audio/mp4", "audio/aac", "audio/flac",
)

```


* **Severity:** **P1 (High-Impact for Mobile Usability)**
* **Analysis:** Mobile Safari on iOS often reports recorded audio as `audio/x-m4a` or `audio/m4a`. Without normalizing `audio/x-m4a` / `audio/m4a` to `audio/mp4`, iPhone users/judges testing voice orders can receive HTTP 400.
* **Recommended Fix:** Add `audio/m4a` and `audio/x-m4a` to `ALLOWED_AUDIO_MIME_PREFIXES` and normalize them to `audio/mp4` in `_normalize_mime_type`.
* **Regression Test:** POST a small mock upload with `content_type="audio/x-m4a"` and verify it is normalized to `audio/mp4` and accepted.
* **Estimated Effort:** 10 minutes.

---

### P2 — Optional Polish

#### P2-1: `infra/setup.sh` Hardcodes Default Project ID

* **Location:** `infra/setup.sh:8`
* **Code Evidence:**
```bash
PROJECT_ID="${PROJECT_ID:-gemini-sprints26hyd-1260}"

```


* **Severity:** **P2 (Optional Polish)**
* **Recommended Fix:** Require explicit `PROJECT_ID` or echo a clear warning before running `gcloud` mutations so it is never accidentally run against the wrong project.
* **Estimated Effort:** 5 minutes.

#### P2-2: Duplicate `@router.post` Routes on Orders Router

* **Location:** `backend/app/routers/orders.py:35-36`
* **Code Evidence:**
```python
@router.post("/confirm", response_model=OrderRecord, status_code=201, dependencies=[Depends(require_csrf)])
@router.post("", response_model=OrderRecord, status_code=201, dependencies=[Depends(require_csrf)])

```


* **Severity:** **P2 (Optional Polish)**
* **Analysis:** Both `/api/orders/confirm` and `/api/orders` map to `confirm_order`. Keeping both works cleanly for backward compatibility, though OpenAPI clarity benefits from documenting one as deprecated if unused.
* **Estimated Effort:** 5 minutes.

---

### P3 — Future Development

* **P3-1: Persist Auth, Rate Limits, and Revocations in Firestore** (if scaling beyond `--max-instances=1`).
* **P3-2: Add Structured Telemetry & Audit Logs** for `asr_latency_ms`, `gemini_latency_ms`, `owner_edit_distance`, and `clarification_rate` in Cloud Logging.
* **P3-3: Add Automated Playwright Mobile Viewport Tests** for Telugu glyph rendering (`Noto Sans Telugu`) and touch-target ergonomics on Android Chrome and iOS Safari.

---

## Reconciliation With Previous Claude Findings & Architecture Review

* **Path Traversal (`_resolve_safe_static_file`):** Confirmed fixed in `backend/app/main.py:44-58` (`resolve(strict=True)` + `is_relative_to(resolved_root)` + rejecting `..`, `\`, `\x00`).
* **Production Secret Gate (`_validate_production_secrets`):** Confirmed fixed in `backend/app/main.py:30-41` (blocks startup if `OWNER_PIN_HASH` missing or `SESSION_SIGNING_KEY < 32` chars in production).
* **CSRF Double-Submit Validation (`require_csrf`):** Confirmed active in `backend/app/dependencies.py:50-63` using `hmac.compare_digest` on both `X-CSRF-Token` header and `kisan_csrf` cookie.
* **Prompt Injection Defense:** Confirmed active in `backend/app/services/gemini_service.py:12,31-33,98,199-201` (`sanitize_untrusted_text` strips XML breakout tags; system prompt treats `<untrusted_shopkeeper_instruction>` as untrusted data; writes remain gated behind explicit confirmation endpoints).
* **Telugu Domain & Safety Rules:** System instruction (`gemini_service.py:85-98`) explicitly encodes Telugu fractions (`పావు`, `అర`, `ముప్పావు`, `కిలోన్నర`, `పావుతక్కువ రెండు`, etc.), Telangana verbs (`వేయి`, `కట్టు`, `పెట్టు`), self-correction markers (`కాదు`, `సారీ`, `చాలు`), unconfirmed `GREEN_TEA_PACKETS` weight protection, and wholesale sack weight clarification.
* **Container & Supply Chain:** `Dockerfile:1-30` uses a multi-stage Node 22 + Python 3.11-slim build, runs as non-root `appuser`, installs from `backend/requirements.lock`, and sets `APP_ENV=production` and `COOKIE_SECURE=true`.

---

## Technical Judge Perspective

Kisan AI stands out for **authenticity and disciplined engineering**:

* Real shop workflow grounded in Sircilla, Telangana rather than a generic chatbot wrapper.
* Clear human-in-the-loop safety (`Speak → Understand → Confirm → Act`) with strict catalog allowlisting and prompt-injection defenses.
* Clean repository abstraction (`SQLiteShopRepository` vs. `FirestoreShopRepository`) enabling isolated Judge Demo Mode alongside production Firestore.
* Honest separation between static review, mocked unit tests, external AI Studio experiments, and pending live Cloud Run/audio verification.

To maximize competition readiness before **December 29, 2026, 11:59 PM IST**, focus on closing **P0-1** (live Gemini model verification), **P0-2** (`--max-instances=1` or Firestore auth), **P0-3** (SDK-level timeout), and **P1-3** (iOS `m4a` MIME normalization), followed by recording 3–5 real Telugu audio clips for the live demo.
