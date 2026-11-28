# Revised customer flow - backend audit

Reviewed: 27 October 2026. Scope: source inspection and focused existing unit/contract tests; no backend code/configuration changes, migrations, database mutations or deployment verification. Latest product scope: [APP_V1_PLAN.md](APP_V1_PLAN.md).

## Findings

| Requirement | Evidence / current behavior | Remaining work |
|---|---|---|
| Email/password/mobile signup | [auth routes](../backend/app/api/v1/customer/auth.py), [signup service](../backend/app/modules/auth/signup.py): signup, verify-email and resend-code exist. Email code plus original password creates the account and returns tokens. Phone is normalized; no phone OTP. | App has no signup/verification flow yet. Real email delivery is required. Verification is an additional existing backend step, not immediate account creation on form submission. |
| Five-day access pending approval | [settings](../backend/app/core/config.py): `trial_days = 7`; [signup](../backend/app/modules/auth/signup.py) sets deadline at successful verification. | **Done 2026-11-25:** `trial_days = 5` and `.env.example` updated; accounts verified before then keep their stored seven-day deadline. Original note: change server policy to five days; `.env.example` also says seven. Effective deployment environment was not inspected. Changing the default alone does not alter deadlines already persisted; backend owner must decide existing-account treatment. |
| Block expired accounts / approve later | [access policy](../backend/app/modules/customers/access.py), [session repository](../backend/app/modules/auth/repository.py), [auth service](../backend/app/modules/auth/service.py), [admin service](../backend/app/modules/customers/admin_service.py): active + approved or unexpired access; login, refresh and protected requests enforce it. Approval can happen after expiry. | Add app blocked-access state. Login returns `trial_expired`, but protected access can return `invalid_token` and refresh a generic refusal: do not assume every expiry yields the same code. Use known profile deadline carefully and offer login/retry, never label every 401 as approval expiry. Verify exact five-day boundaries against a test database. |
| Email login/profile | [auth schemas](../backend/app/modules/auth/schemas.py), [profile schemas](../backend/app/modules/customers/schemas.py): email login, phone, `access_status`, `trial_ends_at`. | App generated types, transport and profile still use username. Regenerate types and migrate together; old request body does not match the new API. |
| No default bearings | [catalog route](../backend/app/api/v1/customer/catalog.py) allows empty `q` and returns catalogue data. | App must suppress empty-query fetches and show instructions. No backend change necessary for this UX. |
| Single-brand cards | [catalog schemas](../backend/app/modules/catalog/schemas.py) return bearing + multiple brand/supplier/type options. | Backend grouping still differs from requested cards. App can split by bearing/brand, but exact option must remain explicit if multiple supplier/type choices exist. Count/paginate carefully: API total counts bearings, not flattened cards. |
| City/company filtering | Catalog accepts `brand_id` and `supplier_id`; `/brands` returns active brands across the catalogue. [supplier model](../backend/app/modules/suppliers/models.py) and customer schemas contain no city. | City data/filter support and search-scoped filter choices are missing. `/brands` is not scoped to the query or other filters. Confirm company=brand/manufacturer and city=supplying location against real data; supplier is a distinct entity. |
| Result-valid choices | Search returns items/total only; no city/company facets. | Backend needs query-scoped facet metadata covering all matching pages, with valid combinations under other selected criteria. A full-result client fetch is not a scalable workaround. Do not filter only the loaded page. Endpoint/field names remain to be agreed, not invented in app types. |
| Settled quantity availability | [availability service](../backend/app/modules/availability/service.py): positive integer up to configured maximum (100,000 default), boolean-only answer, audit and rate limiting. | Debounce/wheel/stale-response handling is app work. Default limits are 10/option/day and 200/customer/day; quote rechecks consume them too. Evaluate UX with backend owner before release. Never bypass anti-probing limits. |
| Ordering unavailable quantities | [quote service](../backend/app/modules/quotes/service.py): rechecks stock, returns 409 `order_consent_required` without consent; with consent saves `is_backorder`. | App must collect consent, including when availability changes between check and submission. Unavailable remains eligible for an explicit request, not an automatic order. |
| Email / WhatsApp reply selection | [quote schemas](../backend/app/modules/quotes/schemas.py): required `reply_via`; service snapshots account email/phone as `reply_to`; missing phone is rejected. | App reply-choice sheet and updated submission models are missing. No automatic WhatsApp reply transport is implemented by this feature. |
| Business notification | Quote service queues one internal email with reply preference/address; [template](../backend/app/modules/notifications/emails.py) includes quantity, bearing, customer and ordering details. No supplier email. | [sender factory](../backend/app/container.py) supports only fake email and rejects fake in production. A real provider, business inbox and running outbox worker are release blockers for both signup and quote emails. |
| Safe submission/history | Quote service persists snapshot + outbox transactionally, scopes history to customer, supports idempotent retry keyed by customer/option/quantity/reply preference. | Integrate in app and verify with database. History list has status/offset/limit but not brand/type/quantity filtering; complete history filtering needs a contract strategy. Hide status in app per owner scope. |

## Test evidence

Executed from `backend` using its existing `.venv`:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/unit/test_signup.py tests/unit/test_quote_service.py tests/unit/test_quote_emails.py tests/unit/test_catalog_api.py tests/unit/test_availability_service.py tests/contract -q
```

Result: **64 passed, 15 failed**. All 15 failures encountered `ZoneInfoNotFoundError` for `Asia/Karachi` or `UTC`, caused by missing `tzdata` in this Windows environment. Failures include quote creation/consent/reply/idempotency/history tests and email rendering. They do not establish those behaviors as passing; the environment must be fixed and tests rerun. No dependency changes were made during the audit.

Signup/approval, catalogue, availability and stock-safe contract tests in the selected run passed. These use test doubles; they do not prove migrations are applied, real emails are delivered, or a deployed API is configured for five days. Database integration tests and physical-device/live-server tests were not run. Migration files 0006 (signup) and 0007 (reply channel) exist; deployment state is unverified.

## Backend handoff before live app completion

1. Set and test five-day approval policy, including already-created accounts, exact expiry and late approval. Keep enforcement on login, refresh and every private request.
2. Resolve city ownership and company naming; expose city filtering plus result-scoped city/company choices over the full result set. Verify multiple supplier/type options cannot be mistaken for the same orderable item.
3. Fix timezone-data availability for supported backend environments and rerun the failed checks; verify migrations on an isolated test database.
4. Implement/configure real email delivery and worker; test verification-code delivery and a business-only quote email with each reply channel and unavailable consent.
5. Agree availability request budgets for the settled-selector UX and complete-history filtering. Return an updated OpenAPI contract for the app to regenerate types.

The web admin portal remains later work. Existing admin approval endpoints are available for backend testing; this audit does not build the portal.
