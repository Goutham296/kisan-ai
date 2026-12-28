# Kisan AI — Automated Test & Build Results (Phase 4G)

**Run Date:** 2026-12-29 02:47 IST  
**Environment:** Local macOS (Python 3.11.4, Node v22.23.5, SQLite, `google-genai==3.12.0`)

---

## 1. Backend Automated Test Suite (`pytest` — Explicitly Labeled Test Doubles Only)
**Command:** `PYTHONPATH=backend:backend/tests backend/.venv/bin/pytest -v backend/tests`  
**Result:** **52 passed, 0 failed, 0 warnings in 4.31s**

- `backend/tests/test_api.py` — **11 passed**
- `backend/tests/test_independent_baseline.py` — **6 passed** (independent security QA suite)
- `backend/tests/test_phase4e_hardening.py` — **11 passed** (includes Phase 4G `test_flat_schema_and_interactions_timeout_and_prompt_504` & `test_generate_content_primary_path_for_text_and_audio`)
- `backend/tests/test_release_gate_regressions.py` — **17 passed**
- `backend/tests/test_security_and_edge_cases.py` — **7 passed**

## 2. Frontend Automated Tests & Production Build
- **Command:** `node --test frontend/tests/*.test.mjs`  
  **Result:** **12 passed, 0 failed in 120.5ms** (`behavior.test.mjs`: 4 passed; `i18n.test.mjs`: 3 passed; `pwa-and-ui.test.mjs`: 5 passed).
- **Command:** `npm --prefix frontend run build` (`tsc -b && vite build`)  
  **Result:** **PASS in 1.41s** (`dist/index.html` 0.70 kB gzip, `dist/assets/index-CiWFS-6u.css` 4.83 kB gzip, `dist/assets/index-B2TERuF0.js` 69.10 kB gzip, plus `manifest.webmanifest`, `sw.js`, and 3 PNG icons).

## 3. Simulated Browser & 5-Viewport Responsive Audit (`http://127.0.0.1:8080/`)
- **Console errors:** `0`; **Failed network requests:** `0` (`9/9` HTTP `200`).
- **PWA asset checks:** `/manifest.webmanifest` (`200`), `/sw.js` (`200`), `/icons/icon-192.png` (`200`).
- **Responsive widths (`360px`, `390px`, `768px`, `1024px`, `1440px`):** Zero horizontal overflow (`body`/`header`/`main` widths `≤` viewport width), mobile bottom nav on `<768px`, desktop top nav on `≥768px`.
- **Bilingual toggle & reload persistence:** Verified `తెలుగు ↔ English` persists across `page.reload()`.
- **Physical mobile device testing (Android/iOS):** **`NOT VERIFIED`** (simulated browser only).

## 4. Controlled Live Gemini Integration Test & Firestore Status
- **Phase 4G Controlled Live Telugu Test (`gemini-3.5-flash-lite` via `client.models.generate_content`):** **PASS in `1,875 ms`** (`customer_name: "రమేష్"`, `LAMSA_MIX_TEA`, `2.0 kg`, `500 g`, `confidence: 1.0`, strict Pydantic validated). Demo workflow verified: `ORD-EBDBBFF02A9D`, `4 × 500 g packs`, `pending → packing`, stock `20.0 → 18.0 kg`. (Note: prior `gemini-helium` calls timed out with server-side `504 DEADLINE_EXCEEDED` at `20,109 ms`; a subsequent HTTP `POST /api/voice/parse-text` call returned `HTTP 502`, not retried per rules.)
- **Live Gemini 56-case Evaluation & Recorded Audio:** Not yet executed (awaiting approval).
- **Firestore Emulator / Live DB Verification:** **`NOT VERIFIED`** (`firebase` and `cloud-firestore-emulator` not installed locally; cloud provisioning remains paused).
