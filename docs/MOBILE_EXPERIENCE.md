# Customer app screen map

Updated: 27 October 2026. Scope and acceptance criteria: [APP_V1_PLAN.md](APP_V1_PLAN.md). Backend support: [audit](APP_BACKEND_AUDIT.md).

| Screen / surface | Purpose and key states |
|---|---|
| Login | Email/password, create-account link, secondary admin reset/setup route; invalid credentials, offline, throttled, expired approval window |
| Create account | Email, password, mobile number; validation and submitting; generic signup response does not prove account creation |
| Verify email | Existing backend requires code plus signup password; resend cooldown, invalid/expired code, attempts exhausted; successful verification starts account access |
| Approval pending / blocked | Five-day deadline passed without approval; retry access, support and logout; approval permits entry again, deactivation stays blocked |
| Home / Search tab | Before a query: branding, app introduction and short search/quantity/quote tips; no bearing list or blank-query fetch |
| Search results | Paginated matches; text cards with bearing name/number and exactly one brand; loading, no matches, offline/retry |
| Filter sheet | City/company choices from all current matches; dependent valid choices, draft Apply/Reset/Cancel, loading/error; no invented choices |
| Bearing / quantity | Identity and exact option, large editable quantity with vertical snapping selector and accessible step controls; debounced settled-value checks, available/unavailable, 429, offline, stale-result protection |
| Quote reply sheet | Email or WhatsApp with destination shown; ordering consent if unavailable; cancel, submit, validation, stock-change conflict, uncertain retry |
| Confirmation / request detail | Persisted reference, bearing/brand/type, quantity, date, reply channel/destination and backorder indication; no status tracking |
| My Requests | Own history, search and brand/type/quantity-range filters; loading, empty, pagination, refresh/error |
| Account | Email/mobile/profile, approval deadline/state, support, sign-out |
| Update required | Minimum-version explanation, store link and retry |

## Journey rules

Signup -> verify email (existing backend requirement) -> signed-in instructional home. Subsequent login uses email/password. Access is temporary for five days until approved; check the server on restore/foreground and gate private screens at known expiry. This is an approval window, not a paid subscription.

Home -> non-empty search -> single-brand card -> exact option and quantity -> settled availability -> Request quote -> choose reply channel and any ordering consent -> submit -> persisted reference -> history. Clearing search restores home tips. Back preserves the previous query; completed submission returns to history without duplicating routes.

A card may not mix brands. Backend grouped results can contain several supplier/type options even for one brand; require an unambiguous option before making availability or quote calls. Do not choose the first option silently.

A changed quantity/option immediately invalidates the previous availability. Do not check during wheel movement, on every keystroke, in the background, or after a rate limit automatically. Show "We can order it for you on request" when unavailable; explicit consent belongs in the quote sheet. If the backend discovers changed availability on submission, return to that consent step.

Quote success means saved, not email delivered. The business receives an internal notification and replies manually by the chosen channel. No customer status tracking, supplier messaging, checkout, payment or admin UI. Demo remains development-only and makes no backend calls; no customer-facing preview disclaimer per owner instruction.
