# Bearing Badal customer app - V1 plan

Updated: 27 October 2026. Scope: Android/iOS customer app. Web admin is a later project; backend changes are a separate handoff.

This revision implements the owner's 27 October instructions and supersedes conflicting flows in the original DOCX documents and older plans. Keep the existing Expo/React Native stack and visual theme. See [screen map](MOBILE_EXPERIENCE.md), [UI direction](APP_UI_DIRECTION.md), [delivery checklist](MOBILE_PLAN.md), and [backend audit](APP_BACKEND_AUDIT.md).

## Customer journey

1. **Create account:** email, password and mobile number. Login uses email/password. The current backend additionally requires an emailed verification code before account creation and issues a session on successful verification. Retain that existing verification step in the implementation plan; phone validation currently checks format, not ownership. Do not claim phone OTP verification exists.
2. **Five-day approval window:** a newly created, verified account may use the app while awaiting admin approval. The working interpretation is five consecutive 24-hour days from account creation, matching the backend's verification-time start. Approval removes the deadline; deactivation still blocks access. At expiry without approval, block private app features and show an approval-pending screen with retry, support and sign-out, rather than a broken app. Server time/access checks are authoritative. Revalidate on foreground and handle expiry while the app is open. Backend default changed to five days on 2026-11-25 (earlier accounts keep their stored deadline).
3. **Home:** logo, search field, a short explanation and useful tips: "Enter a bearing number to search", "Choose the quantity you need", "Request a quote and choose how we reply". No default bearing cards and no empty-query catalogue request. Clearing search restores this home state.
4. **Search results:** show all matches through pagination. Each text-only card shows only bearing name/number and one brand, with a navigation arrow. Never combine brands in a card. Preserve stable bearing/brand/option identities; do not assume display names uniquely identify records. Current API groups options under a bearing, so adapt by bearing + brand without hiding matches. If several supplier/type options remain, resolve the exact option explicitly before checking availability or requesting a quote.
5. **Filters:** city and company in a compact sheet with draft selections, Apply, Reset and Cancel. Choices must come from the full matching result set, not a global list or only the loaded page. Recompute valid combinations as criteria change; disable impossible choices, preserve a clear/reset route and discard invalid selections on a new query. Working terminology: company means bearing brand/manufacturer (matching current `/brands` wording); supplier remains a separate internal identity. City must represent the actual supplying location, not the customer's city. Confirm these mappings with the backend data owner before city/company integration; no invented city data.
6. **Quantity detail:** bearing identity followed by a prominent central editable integer. Support typing and a vertical snapping/scroll selector, plus accessible increment/decrement actions. Use a bounded/virtualized selector rather than rendering 100,000 rows. Quantity starts at 1; validate against server limits. On initial settled value and after typing pauses or scrolling settles, debounce approximately 600 ms before checking availability. Never call per animation frame or intermediate wheel value. Cancel queued checks and ignore stale responses after option/quantity changes. Show only checking / available / unavailable / error; never stock counts.
7. **Unavailable:** show "Not available in this quantity. We can order it for you on request." Keep Request quote available after a completed check, with explicit consent to ordering in the confirmation sheet. This records a request, not payment, a purchase order, or a guaranteed delivery date.
8. **Request quote:** tapping opens a sheet asking Email or WhatsApp, showing the account destination, quantity and bearing. Do not silently select a reply channel. For unavailable quantities, require agreement to ordering on request. Confirm sends `reply_via` and `order_consent` with a stable idempotency key. If stock changes and the backend returns `order_consent_required`, ask for consent before retrying; never set it silently. Success requires server persistence. The business receives an email and replies manually on the chosen channel; no supplier email or automatic WhatsApp message is promised.
9. **My Requests:** personal history, reference, bearing/brand/type, requested quantity, date, reply preference/destination and ordering-on-request indication. Keep search and brand/type/quantity-range filters; no customer status badges, tracking or timelines. History filter completeness across pages remains an API dependency.
10. **Account:** email, mobile, available profile fields, approval state/deadline, support and logout. Keep admin-issued password setup/reset as a secondary route using email. No public admin, supplier, payment or checkout features.

## Implementation phases

### 1. Updated demo and contract alignment

Regenerate app-local OpenAPI types; migrate username login/profile assumptions to email. Update synthetic fixtures for signup/verification, pending/expired access, search-first home, single-brand cards, quantity selector, filters and reply selection. Keep demo development-only and isolated from API calls; customer-facing demo disclaimers remain removed per owner instruction. No email-delivery claims.

Done when: the revised walkthrough works without backend access, invalid inputs and stale availability are handled, and preview tests pass. City fixtures are synthetic, not evidence that live city filtering exists.

### 2. Live identity and access

Integrate signup, verify-email, resend-code, email login, profile, secure restore, refresh, logout and minimum-version checks. Handle rate limits, invalid/expired codes, duplicate signup's generic response, disabled accounts and expiry. Keep signup password in transient memory only until verification; clear on completion/cancel and require re-entry after restart. Use backend `access_status` and `trial_ends_at`, never a client-created five-day entitlement. Obtain the backend five-day policy fix and real verification email delivery.

Done when: signup/login and exact expiry/approval boundaries work on staging, including previously issued tokens, foreground restoration and approval after expiry.

### 3. Search and quantity

Connect paginated search, single-brand card mapping, exact option selection and result-scoped city/company filters after API gaps are resolved. Debounce/cancel requests, retain query when returning from details, and virtualize long lists. Connect settled quantity checks without polling or automatic retries. Existing limits are 10 checks per option/day and 200 per customer/day; quote rechecks also consume the budget. This is a usability risk for a wheel selector and must be tested/agreed with the backend owner, not bypassed.

Done when: blank home makes no catalogue call, all matching pages are reachable, filter choices remain accurate beyond page one, and fast quantity changes cannot display stale results or flood checks.

### 4. Quote, history and pilot

Connect reply-choice/consent sheet, idempotent quote submission, request detail/history and business-email verification. Preserve a key across uncertain retries of the same intent; changing option, quantity or reply preference is a new intent. Never auto-submit offline. Verify missing phone, stock change, duplicate tap, request failure and account isolation. Complete signed iOS/Android device checks, support details and production email configuration before pilot.

Done when: a real staging request persists once, the business receives the correct email, chosen reply details are accurate and both platforms pass the revised journey.

## Security, performance and release checks

- SecureStore for tokens; HTTPS outside local development; serialize refresh rotation. No passwords/tokens/verification codes in logs, analytics or persisted app state. Keep backend/admin credentials out of the app.
- Server enforces approval and customer ownership on every private request. A client countdown is informative only. Do not reveal cached private screens after known expiry; ordinary network failure must not be reported as rejection.
- Never receive/display stock counts or supplier contact details. Clear account caches and cancel requests on logout/account change. No persistent catalogue/history cache in v1.
- No availability polling, background refetch or repeated checks for an unchanged settled value. A prior response is not current after edits or offline transitions. Handle 429 with a clear stop/retry state; never automatically retry it.
- Reuse bundled fonts/icons and existing UI components. Avoid large wheel/UI dependencies without measured need. Measure native build size after asset/dependency changes.
- Safe areas, keyboard, text scaling, screen-reader adjustment controls and normal iPhone portrait fit must remain usable. Back navigation pops naturally.
- Typecheck, lint, focused preview tests, native exports and signed physical-device tests. Cover expiry boundary, late approval, rapid typing/scrolling, stale responses, result-scoped filters across pages, unavailable consent, reply-channel choice and idempotency.
- Verify database migrations and real email delivery in staging. Unit tests and source inspection do not establish deployment readiness. No backend or admin implementation is authorized by this documentation update.

## Current implementation distinction

The existing app is the previous demo flow, with username-based generated auth types and sample catalogue/quotes. It has not yet implemented this revised journey. Backend support is partial; the detailed evidence and handoff are in [APP_BACKEND_AUDIT.md](APP_BACKEND_AUDIT.md). Start with phase 1 after this plan update.
