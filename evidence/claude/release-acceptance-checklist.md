# Kisan AI: Release Acceptance Checklist

**Baseline:** the pre-Phase-4 snapshot reviewed earlier. **No fix has been verified.** Every item is `NOT VERIFIED` until the updated source and test evidence are inspected.

## How to accept an item

Status values: `NOT VERIFIED`, `PASS`, `FAIL`, `DEFERRED` (with owner and reason).

Every item needs this common evidence, in addition to its own:

- Commit hash or new source snapshot, with the changed file paths.
- Names of the automated tests and the complete, unedited test output.
- For new tests, proof that they fail on the old code and pass on the new code, where practical.
- Manual checks: date, device, browser, steps, actual result and a screenshot or recording.
- No secrets, PINs, cookies or real customer data in any evidence.

## Release gate

| Group | Rule |
|---|---|
| C1 to C5 | All must pass. No deferral for a public deployment. |
| H1, H3, H4 | Must pass before a public URL is shared. |
| H2 | Must pass if Firestore is used. |
| H5 to H8, N1 to N3 | Pass, or defer in writing and keep out of the demo claims. |
| Medium, Low | May be deferred with a note. |

## Critical

### C1. Static file path traversal
- **Expected:** only files inside `frontend/dist` are served. Anything else returns 404 or `index.html`.
- **Positive:** `/`, a real asset under `/assets/` and a client route all load.
- **Negative:** `/%2e%2e/%2e%2e/README.md`, `//etc/hostname`, `..%2f..%2fREADME.md`, double-encoded and backslash variants, and a symlink pointing outside `dist` expose nothing. Send with `curl --path-as-is`.
- **Regression:** parametrised HTTP test against a temporary `dist` containing a sentinel file outside it.
- **Evidence:** test output, plus `curl` status and body against the running build (and the deployed URL if there is one).
- **Remaining risk:** if a vulnerable build was ever reachable by others, rotate the signing key, PIN and API key.

### C2. Multi-item order data loss
- **Expected:** every parsed line is visible, editable, removable and submitted. Restock handles every line or says it cannot.
- **Positive:** 10 kg regular, 0.5 kg elaichi and 5 green tea packets save as three lines with three correct deductions.
- **Negative:** one line has insufficient stock: nothing is saved and no stock changes. One unsupported line blocks confirmation until resolved.
- **Regression:** backend multi-line atomicity test; UI test that the request body holds all lines.
- **Evidence:** request payload, saved order and stock before and after.
- **Remaining risk:** Gemini may omit a spoken item. The owner must check the list against what was said.

### C3. Ambiguous or unsupported commands creating orders
- **Expected:** only a resolved `create_order` can create an order. No product is preselected for an unknown item. Each other intent has its own screen or a clear "not supported" message.
- **Positive:** an ambiguous flavour is clarified or chosen by the owner, then confirms.
- **Negative:** "2 kg sugar", "mark Ramesh's order ready", "hello" and a command with no quantity create no order and change no stock.
- **Regression:** one UI test per intent value, plus `needs_clarification` and an empty item list.
- **Evidence:** recording of each negative case and unchanged order count.
- **Remaining risk:** the model may confidently pick the wrong supported product. Also, the server cannot tell that a payload was never clarified, so this control lives in the UI.

### C4. Stale confirmation state
- **Expected:** each new proposal resets all fields, edit flags, timer and request ID. A retry of the same proposal keeps its request ID.
- **Positive:** order A then order B shows only B's values.
- **Negative:** edit A, then speak B without closing: none of A's edits appear. A slow reply for A arriving after B does not replace B.
- **Regression:** UI test that renders two proposals in sequence.
- **Evidence:** recording and both request IDs.
- **Remaining risk:** an unconfirmed proposal A is discarded when B arrives. Warn the owner or confirm before replacing.

### C5. Unauthorised owner account initialisation
- **Expected:** in production, the app refuses to start without the PIN hash and signing key, and `setup-pin` is disabled. Local first-run setup still works.
- **Positive:** the configured PIN logs in after a restart and on a new revision.
- **Negative:** anonymous `setup-pin` in production is refused on a fresh container with an empty local database.
- **Regression:** startup test for each missing secret; production-mode `setup-pin` test.
- **Evidence:** test output, redacted service configuration showing secret references, and the refused request.
- **Remaining risk:** a single shared 6-digit PIN, no per-user audit, manual PIN recovery.

## High

### H1. Invalid order status transitions
- **Expected:** only `pending → packing → ready → dispatched`; cancel only before dispatch; `cancelled` and `dispatched` are final. Status check and write are atomic.
- **Positive:** the full forward path succeeds.
- **Negative:** `dispatched → pending`, `pending → dispatched` and any change after cancel return 409. A concurrent cancel and status update never restore stock twice.
- **Regression:** full transition matrix for both repositories.
- **Evidence:** matrix test output and stock totals.
- **Remaining risk:** a mistaken tap has no undo; returns need a separate process.

### H2. Duplicate-SKU stock restoration
- **Expected:** cancel restores the sum of all lines for each SKU, once.
- **Positive:** 1 kg plus 0.5 kg of one product restores 1.5 kg.
- **Negative:** a second cancel returns 409 and changes nothing.
- **Regression:** same test on SQLite and Firestore.
- **Evidence:** Firestore emulator or real Firestore output. SQLite alone does not prove this fix.
- **Remaining risk:** orders already cancelled wrongly need a stock recount.

### H3. PIN rate-limit bypass
- **Expected:** a limit the caller cannot reset by changing headers, plus a global limit on failures.
- **Positive:** the correct PIN works below the limit and after the lockout expires.
- **Negative:** rotating `X-Forwarded-For`, parallel guesses and clearing cookies still reach 429.
- **Regression:** spoofed-header and concurrency tests with a controlled clock.
- **Evidence:** test output and a check of which header value the deployed proxy actually sets.
- **Remaining risk:** a global limit lets an attacker lock the owner out. Instance-local counters reset on restart.

### H4. Gemini quota abuse
- **Expected:** parsing is limited per session, per client and globally per day, before Gemini is called. New demo sessions do not reset the limits.
- **Positive:** a judge can complete a normal demo within the allowance.
- **Negative:** looping demo logins and parallel requests get 429, and the Gemini test double is not called.
- **Regression:** call-count assertions for text and audio.
- **Evidence:** test output and the configured limits.
- **Remaining risk:** a distributed caller can still exhaust the daily cap and stop the demo. Keep manual entry working.

### H5. Blocking Gemini requests
- **Expected:** a slow call blocks neither health checks nor order actions; calls time out with a clear message.
- **Positive:** `/api/health` answers quickly while a parse is delayed 10 s.
- **Negative:** a hanging or failing model returns an error within the timeout; no order is created and input is kept.
- **Regression:** concurrency test against a real server with a delayed test double.
- **Evidence:** timings, timeout value, and latency of at least 10 live calls (median and slowest).
- **Remaining risk:** provider outages and exhausted worker threads under load.

### H6. Product price and stock editing
- **Expected:** the owner can set price, correct stock and edit names, aliases and pack sizes from a phone.
- **Positive:** a new price and actual stock persist after reload and drive the next order total.
- **Negative:** negative, blank, non-numeric and enormous values are rejected with a Telugu message. An edit made from a stale screen does not undo a new order's deduction.
- **Regression:** API validation and stale-edit tests; UI edit test.
- **Evidence:** phone recording and stored values.
- **Remaining risk:** no stock history, so mistakes are hard to trace.

### H7. Telugu localisation
- **Expected:** in Telugu mode, a full order needs no English: product names, packing text, warnings, errors, login and buttons.
- **Positive:** speak, review, confirm, pack and dispatch entirely in Telugu.
- **Negative:** trigger low stock, bad PIN, expired session, mic denial, offline and model failure: all messages are Telugu.
- **Regression:** check that every translation key exists in both languages; error codes mapped to translations.
- **Evidence:** 360 px screenshots and feedback from a Telugu-reading user.
- **Remaining risk:** text-to-speech may have no Telugu voice on some phones.

### H8. Extraction accuracy metric
- **Expected:** "—" with no data; labelled as the share confirmed without edits, with the sample size.
- **Positive:** 4 AI orders with 1 edit shows 75% (n=4).
- **Negative:** no orders, only manual orders or only demo orders show "—". Changing order type or notes counts as an edit.
- **Regression:** metric tests for those cases.
- **Evidence:** test output and screenshot. Any accuracy claim in the pitch needs a separate labelled Telugu evaluation.
- **Remaining risk:** the value comes from the client and excludes rejected proposals.

## Medium

### M1. Default pack size
- **Expected:** an unspecified pack size resolves to a supported size that divides the quantity, or asks.
- **Positive:** 0.25 kg gives one 250 g pack.
- **Negative:** 0.3 kg asks or offers bulk; a product without 500 g never submits 500.
- **Regression:** UI and backend packing cases for voice and manual entry.
- **Evidence:** test output and preview screenshots.
- **Remaining risk:** the chosen pack size may not be what the customer wants.

### M2. Failed entry and retry
- **Expected:** input and request ID are kept until success; an already-saved retry is shown as saved.
- **Positive:** retry after a network failure saves one order.
- **Negative:** server saves but the response is lost: retry creates no second order.
- **Regression:** test both failure points for voice, text and manual.
- **Evidence:** network-interruption recording and order count.
- **Remaining risk:** a page reload loses the ID; check the order list before re-entering.

### M3. Weight products without pack sizes
- **Expected:** decimals are accepted for weight units.
- **Positive:** 1.5 kg saves and deducts 1.5.
- **Negative:** 1.5 packets and zero are rejected.
- **Regression:** unit matrix including `KG` and spaces.
- **Evidence:** test output.
- **Remaining risk:** free-text units invite spelling variants.

### M4. Firestore product update overwrite
- **Expected:** only changed fields are written, inside a transaction.
- **Positive:** price change keeps stock intact.
- **Negative:** concurrent order and product edit keep both changes.
- **Regression:** emulator concurrency test run repeatedly.
- **Evidence:** emulator output.
- **Remaining risk:** two deliberate stock corrections still resolve as last write wins.

### M5. Demo seed data in the owner database
- **Expected:** a real shop starts with no synthetic orders or stock presented as real.
- **Positive:** demo mode still shows the sample data.
- **Negative:** a fresh owner database has no demo orders; restart does not re-seed.
- **Regression:** seeding tests for both repositories.
- **Evidence:** fresh-start screenshots for both roles.
- **Remaining risk:** an existing database needs a careful one-off cleanup.

### M6. Telugu fractions
- **Expected:** ఒకటిన్నర = 1.5 and ముప్పావు = 0.75 kg.
- **Positive:** both parse in typed and spoken form.
- **Negative:** పావు (0.25), అర (0.5) and ముప్పావు are not confused.
- **Regression:** prompt test plus a recorded live evaluation set.
- **Evidence:** table of utterance, expected, actual and model ID. A test double proves nothing here.
- **Remaining risk:** dialect, noise and model changes.

### M7. Test coverage and progress record
- **Expected:** tests cover C1 to C5 and H1 to H4, plus UI confirmation; `progress.md` matches actual results.
- **Positive:** a clean run passes.
- **Negative:** reverting a fix makes its test fail; no test reaches the live API by accident.
- **Regression:** one documented command for backend tests and one for the frontend build.
- **Evidence:** full output with pass, fail and skip counts.
- **Remaining risk:** passing tests do not prove speech accuracy or mobile behaviour.

## Low

| ID | Expected | Positive test | Negative test | Regression | Evidence | Remaining risk |
|---|---|---|---|---|---|---|
| L1 Short order IDs | Long unique IDs or collision retry | New order saves | Forced collision overwrites nothing | Mock ID generator | Test output | Long IDs are hard to read aloud |
| L2 Logout revocation | Old token stops working | Fresh login works | Replayed cookie gets 401 | Replay test | Test output | If deferred, stolen tokens live until expiry |
| L3 Raw model errors | Generic translated message, redacted log | Failure shows message | Response holds no provider text | Force an exception | Response and log sample | Logs may still hold details |
| L4 Root container | Non-root user | App starts and serves | Cannot write application files | Check user ID in image | Image inspection | Base image vulnerabilities |
| L5 Unpinned Python packages | Locked versions | Clean build works | Unlisted version is not pulled | Build from lock | Lock file and build log | Locks need security updates |
| L6 `tsconfig.tsbuildinfo` | Ignored if tracked | Build regenerates it | Clean status after build | Build check | `git status` output | None significant |

## Additional scenarios missed in the first review

These come from the same old snapshot, by reading only. None has been reproduced, so check whether Phase 4 already changed them.

| ID | Severity | Scenario | Expected | Positive test | Negative test | Regression and evidence | Remaining risk |
|---|---|---|---|---|---|---|---|
| N1 | High | Restock has no idempotency key | One restock per confirmation | +5 adds 5 once | Retry after lost response or double tap adds nothing more | API replay test; stock totals | Two intentional restocks must remain possible |
| N2 | High | Stock card shows and speaks model-written text first | Quantities come from database values | Spoken stock equals shown stock | Test double returns a wrong number: it is never spoken or shown | UI test; recording | Wrong product can still be matched |
| N3 | Medium | Leaving Home while recording unmounts the recorder without stopping it | Microphone stops | Stop button sends audio | Tab switch or logout releases the mic and sends nothing | UI test; browser mic indicator | Browser differences |
| N4 | Medium | Parse reply arrives after logout or role change | Reply is discarded | Normal reply shows | Delayed reply never appears in the next session | Delayed-response test | In-flight calls still use quota |
| N5 | Medium | Session expires during an order (8 h) | Return to login, keep draft, save nothing | Re-login and confirm once | Expired cookie gets 401 and no write | Controlled-clock test; recording | Reload loses draft |
| N6 | Medium | Double tap on mic while permission is pending | One recorder | One tap records | Rapid taps leave no live track | UI test with mocked media | Device differences |
| N7 | Medium | Extreme numbers: `1e309`, `0.0004` | 422, nothing stored | 0.25 kg works | No 500 error and no infinite stock | API boundary tests | Plausible typos need sensible maximums |

## Final demo acceptance

Run three times in a row on the demo device:

1. Log in, then speak a multi-item Telugu order.
2. Review, correct one field and confirm once.
3. Move it through packing to dispatch.
4. Check stock by voice and compare with the stock screen.
5. Turn off the network and confirm that the failure is clear and nothing is duplicated.

Record the actual result of each run. A test double must never be presented as live Gemini.
