# Kisan AI — Independent baseline QA

Scope: earlier Phase 3 snapshot, not Phase 4B or 4C. Isolated copy; primary repo untouched. No paid API or cloud calls.

SHA-256 of source ZIP: b3acc2693e438c5dec76f1cd81212b8b000829c1bec8b68e0282b598608e78f7

## Executed results
- Existing suite: 11 passed (1.86s), Gemini test doubles where applicable.
- Six added HTTP regression tests: 1 passed, 5 failed (1.18s).
- Combined: 12 passed, 5 failed.
- Concurrent duplicate order: passed, one creation and four conflicts.
- Restock retry: failed, stock 20 to 30 rather than 25.
- Dispatched to pending: failed, HTTP 200.
- PIN throttling: failed with differing untrusted forwarding headers.
- Judge isolation: failed, second judge stock changed 20 to 19.
- SPA containment: failed, synthetic sentinel outside dist exposed via symlink.

## Required regression verification on latest snapshot
Run the supplied tests in a separate copy. Adapt helper imports and request fields to current API contracts, preserving safety assertions. Restock must deduplicate transactionally; status transitions must be forward-only; rate limits must not trust arbitrary forwarding headers; judge data must be isolated; resolved static file paths must remain within dist. Do not assume these remain unfixed.

## Limitations
Frontend build attempted; dependencies unavailable (see log). Firestore SDK/emulator and Gemini SDK absent; live Gemini and Firestore not verified. No actual audio or browser tests. No production code patches applied because Antigravity is editing a newer version. Test fixture uses synthetic data. Logs redact synthetic CSRF tokens.
