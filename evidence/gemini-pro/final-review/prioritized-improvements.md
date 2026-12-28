# Kisan AI — Prioritized Improvements Plan

Target completion window: **Before December 29, 2026, 11:59 PM IST** (Gemini 4 Sprints Hyderabad Edition).

| Priority | ID | Issue | File & Line | Effort | Why Now |
| --- | --- | --- | --- | --- | --- |
| **P0** | P0-1 | Verify default model `gemini-helium` & `google-genai==3.12.0` Interactions API against live key | `backend/app/config.py:16`, `gemini_service.py:108,146,194` | 20–30 min | Prevents HTTP 404/400 failure during live demo |
| **P0** | P0-2 | Cloud Run ephemeral SQLite auth state (`revoked_sessions`, rate limits, daily cap) | `backend/app/main.py:76-79`, `auth_service.py:65-102` | 10 min (deploy flag) / 2–3 h (Firestore) | Set `--max-instances=1` for sprint demo to keep auth state coherent |
| **P0** | P0-3 | Add SDK-level HTTP timeout to `genai.Client` | `backend/app/services/gemini_service.py:129` | 15–20 min | Prevents threadpool exhaustion if Gemini stalls |
| **P1** | P1-3 | Add `audio/m4a` & `audio/x-m4a` MIME normalization for iOS Safari | `backend/app/routers/voice.py:27-46` | 10 min | Ensures iPhone judges can record and submit Telugu audio |
| **P1** | P1-1 | Decouple per-client voice rate limit from shared Cloud Run proxy IP | `backend/app/routers/voice.py:49-50,94,137` | 20 min | Prevents judges sharing a NAT/proxy IP from blocking each other |
| **P1** | P1-2 | Cap in-memory `demo_repos` cache (LRU/max 50 sessions) | `backend/app/dependencies.py:71-84` | 30 min | Prevents file descriptor/disk growth during heavy demo traffic |
| **P2** | P2-1 | Guard default `PROJECT_ID` in `infra/setup.sh` | `infra/setup.sh:8` | 5 min | Avoids accidental provisioning in wrong GCP project |
| **P2** | P2-2 | Mark legacy/duplicate `/api/orders` vs `/api/orders/confirm` route | `backend/app/routers/orders.py:35-36` | 5 min | Cleaner OpenAPI schema |
| **P3** | P3-1 | Move `AuthService` persistence to Firestore | `backend/app/services/auth_service.py` | Post-sprint | Enables horizontal scaling (`--max-instances > 1`) |
| **P3** | P3-2 | Structured latency & owner edit-distance telemetry | `backend/app/routers/voice.py` | Post-sprint | Quantitative pilot analytics |
| **P3** | P3-3 | Automated Playwright mobile viewport & Telugu font tests | `frontend/tests/` | Post-sprint | Cross-device regression safety |

## Recommended Execution Order (Dec 28–29, 2026)

1. **Tonight (Dec 28):** Run one live Gemini API smoke test with `parse_text` and `parse_audio` (`P0-1`), add SDK-level timeout (`P0-3`), and add `m4a` MIME normalization (`P1-3`). Total: ~1 hour.
2. **Morning (Dec 29):** Fix voice rate-limit keying (`P1-1`), cap `demo_repos` cache (`P1-2`), and deploy to Cloud Run with `--max-instances=1` (`P0-2`). Total: ~1 hour.
3. **Afternoon (Dec 29):** Run the 56-case Gemini evaluation set against the live deployed model and record 3–5 real Telugu voice clips on Android/iOS for the demo backup.
