# Kisan AI: Production Security Checklist

**All items are unverified.** Nothing has been deployed or tested by this reviewer. **[B]** marks a blocker for sharing a public URL. Evidence must be redacted: no secret values, PINs, cookies or customer data.

## 1. Cloud Run
- [ ] **[B]** Correct authorised project and billing confirmed by the account owner.
- [ ] **[B]** Dedicated runtime service account, not the default compute account. *Evidence: service description.*
- [ ] **[B]** `STORAGE_BACKEND=firestore` and `COOKIE_SECURE=true`. *Evidence: redacted environment and secret references.*
- [ ] Public access is intentional; the app enforces its own authentication.
- [ ] One maximum instance for the demo, with concurrency and request timeout set.
- [ ] Request size is limited before the whole upload is read into memory.
- [ ] Security headers: `X-Content-Type-Options`, frame protection, `Referrer-Policy`, a tested Content-Security-Policy, HSTS.
- [ ] API documentation pages (`/docs`, `/openapi.json`) disabled or deliberately left open.
- [ ] Previous working revision known, and rollback steps written.

## 2. Firestore transactions
- [ ] **[B]** Order creation reads idempotency record and stock, then writes order and stock in one transaction.
- [ ] **[B]** Cancel sums quantities per SKU and checks status inside the transaction.
- [ ] Status changes, restock (with idempotency key) and product edits are transactional.
- [ ] Transaction functions have no outside side effects, because they can be retried.
- [ ] Client request IDs are validated (no `/`, bounded length).
- [ ] Direct browser and mobile access to the database is denied by security rules. Server access is controlled by IAM.
- [ ] Runtime role limited to Firestore data access.
- [ ] Tests run against the emulator or a test database, never real shop data.
- [ ] Export or recovery plan for shop data.

## 3. Authentication and sessions
- [ ] **[B]** PIN hash and signing key required at startup; `setup-pin` disabled in production.
- [ ] **[B]** Rate limit cannot be reset by headers, new sessions or restarts, within the documented limits.
- [ ] Signing key is long and random; rotating it logs everyone out.
- [ ] Session cookie is `HttpOnly`, `Secure`, `SameSite=Lax`, with expiry.
- [ ] Tampered, expired and wrong-role tokens get 401.
- [ ] Logout revocation implemented or the risk accepted in writing.
- [ ] PIN is not a common sequence and not the example value shown in the UI or tests.

## 4. CSRF and browser protections
- [ ] **[B]** Every state-changing and Gemini-calling route requires a valid CSRF token.
- [ ] Missing, wrong and other-session tokens get 403.
- [ ] Login, demo login, setup and logout reviewed for cross-site requests.
- [ ] No development origins allowed by CORS in production; never a wildcard with credentials.
- [ ] Customer names, notes and model text render as text, never as HTML.

## 5. Demo isolation
- [ ] **[B]** A demo session cannot read or write any owner data, on every route.
- [ ] **[B]** Demo role comes only from the signed token.
- [ ] Demo data is synthetic, resettable and labelled.
- [ ] One judge's text cannot expose anything sensitive to the next.
- [ ] Switching between owner and demo in two tabs causes no cross-account write.

## 6. API rate limits and Gemini abuse
- [ ] **[B]** Per-session, per-client and global daily limits applied before the model call.
- [ ] **[B]** Audio size, text length and timeout enforced.
- [ ] Audio duration capped in the recorder and on the server.
- [ ] Retries are bounded, with backoff.
- [ ] Model output is schema-validated and checked against the catalog.
- [ ] Spoken and catalog text is treated as untrusted; injection attempts create no action without confirmation.
- [ ] Budget alerts configured. They notify and do not cap spending.
- [ ] Data-use terms of the chosen Gemini tier checked before sending real customer speech. Use synthetic names in the demo.

## 7. Secret management
- [ ] **[B]** API key, PIN hash and signing key come from Secret Manager, access granted per secret.
- [ ] **[B]** No secrets in source, Git history, image, frontend bundle, logs or screenshots.
- [ ] Secret versions pinned or the update process documented.
- [ ] Any exposed key is revoked and replaced, not only deleted from files.

## 8. Concurrent inventory updates
- [ ] **[B]** Two devices ordering the last stock: one succeeds, one gets 409, stock never negative.
- [ ] **[B]** Same request ID sent in parallel creates one order.
- [ ] Simultaneous cancels restore stock once.
- [ ] Cancel against status change ends in a valid state.
- [ ] Restock, edit and order running together lose no update.
- [ ] Stock equals opening stock + restocks ± corrections − active order quantities.

## 9. Container and dependencies
- [ ] Non-root user.
- [ ] Base images and Python and npm packages locked.
- [ ] `.env`, local databases and keys excluded from the build context.
- [ ] Known-vulnerability scan run and results reviewed.
- [ ] Build from a clean checkout succeeds.

## 10. Logging and response
- [ ] Logs hold no PINs, tokens, audio, transcripts or customer details.
- [ ] Failed logins, rate-limit hits and model errors are visible.
- [ ] Written steps to stop public access, rotate secrets and restore data.

## Sign-off

| Field | Value |
|---|---|
| Commit or snapshot | |
| Revision and URL (if deployed) | |
| Blockers passed / total | |
| Deferred items, owner, reason | |
| Decision and date | |

A local-only demo does not pass the cloud items. Mark them `NOT APPLICABLE (not deployed)`, never `PASS`.
