# Kisan AI — Phase 4D Independent Regression Verification

**Verification Date:** 2026-12-28  
**Target Implementation:** Kisan AI Phase 4C (`/Users/gouthamraj/gemini4-sprint/kisan-ai/`)  
**Independent Baseline Reference:** `evidence/independent-qa/extracted/independent-test-report.md` (earlier Phase 3 snapshot, SHA-256 `b3acc2693e438c5dec76f1cd81212b8b000829c1bec8b68e0282b598608e78f7`)

---

## 1. Previous Baseline Results vs. Current Phase 4C Results

| # | Independent Test Case | Earlier Phase 3 Snapshot | Current Phase 4C | Fix Verified |
|---|---|---|---|---|
| 1 | `test_concurrent_duplicate` (Concurrent duplicate order prevention) | **PASS** (1 created, 4 conflicts) | **PASS** (`[201, 409, 409, 409, 409]`, stock `20 → 19`) | Preserved intact |
| 2 | `test_restock_retry` (Duplicate restocking prevention) | **FAIL** (stock `20 → 30` instead of `25`) | **PASS** (stock `20 → 25`, replay blocked `409`) | Phase 4B **N1** transactional `restock_idempotency` |
| 3 | `test_dispatched_cannot_reopen` (Dispatched order status protection) | **FAIL** (`dispatched → pending` returned HTTP `200`) | **PASS** (returned HTTP `409`) | Phase 4B **H1** strict forward `VALID_NEXT_ORDER_STATUS` |
| 4 | `test_spoofed_pin_limit` (PIN rate-limit bypass via spoofed `X-Forwarded-For`) | **FAIL** (spoofed headers bypassed lockout) | **PASS** (6th attempt returned HTTP `429`) | Phase 4 / 4B **H3** direct peer IP + persistent global lockout |
| 5 | `test_judges_isolated_from_each_other` (Judge demo session isolation) | **FAIL** (second judge stock dropped `20 → 19`) | **PASS** (second judge stock stayed `20`) | Phase 4 / 4B per-judge isolated SQLite demo DBs + `_DEMO_REPO_LOCK` |
| 6 | `test_spa_symlink_containment` (Static file & symlink traversal protection) | **FAIL** (sentinel outside `dist` exposed via symlink) | **PASS** (`SYNTHETIC_PRIVATE_QA` not exposed) | Phase 4B **C1** `_resolve_safe_static_file()` containment check |

**Summary:** Earlier baseline `1 passed, 5 failed` → Current Phase 4C **`6 passed, 0 failed` in `1.14s`**.

---

## 2. Adaptation Note (No Security Assertions Weakened)
- Copied `evidence/independent-qa/extracted/backend/tests/test_independent_baseline.py` to [backend/tests/test_independent_baseline.py](backend/tests/test_independent_baseline.py).
- Only `test_spa_symlink_containment` setup was adapted to pass an isolated `tmp_path / "dist"` via `create_app(..., frontend_dist_override=dist)` so the live production `frontend/dist/` build is never deleted during test cleanup. All 6 security assertions are preserved verbatim.

---

## 3. Actual Execution Log (6 Independent Regression Tests)
```text
============================= test session starts ==============================
platform darwin -- Python 3.11.4, pytest-9.2.0, pluggy-1.7.0 -- /Users/gouthamraj/gemini4-sprint/kisan-ai/backend/.venv/bin/python3.11
rootdir: /Users/gouthamraj/gemini4-sprint
plugins: anyio-4.16.0
collected 6 items

kisan-ai/backend/tests/test_independent_baseline.py::test_restock_retry PASSED [ 16%]
kisan-ai/backend/tests/test_independent_baseline.py::test_dispatched_cannot_reopen PASSED [ 33%]
kisan-ai/backend/tests/test_independent_baseline.py::test_spoofed_pin_limit PASSED [ 50%]
kisan-ai/backend/tests/test_independent_baseline.py::test_concurrent_duplicate PASSED [ 66%]
kisan-ai/backend/tests/test_independent_baseline.py::test_judges_isolated_from_each_other PASSED [ 83%]
kisan-ai/backend/tests/test_independent_baseline.py::test_spa_symlink_containment PASSED [100%]

============================== 6 passed in 1.14s ===============================
```

---

## 4. Changed Files
- Archived `evidence/independent-qa/independent-regression-tests.zip` and extracted artifacts in `evidence/independent-qa/extracted/`.
- Added [backend/tests/test_independent_baseline.py](backend/tests/test_independent_baseline.py) (zero production code patches needed; all 5 previously failing bugs were already resolved in Phase 4B/4C).
- Updated `test-results.md`, `independent-review-reconciliation.md`, and `progress.md`.

## 5. Remaining Risks & Unverified Areas
1. **Live Gemini Evaluation (56 cases) & Recorded Telugu Audio:** Still **`BLOCKED`** / **`NOT VERIFIED`** awaiting authorized `GEMINI_API_KEY`.
2. **Firestore Emulator / Live Firestore Verification:** Still **`NOT VERIFIED`** (`firebase` CLI not installed locally; cloud provisioning paused; ₹0 personal spend).
3. **Phase 5 Cloud Run Deployment:** Not approved yet; awaiting organizer-funded GCP billing & explicit user approval.
