# Bearing Badal Mobile App — V1 Plan

Date: 14 October 2026  
Scope: Android and iOS customer app only. Backend and admin-panel implementation are outside this plan; the app consumes the existing customer API.

Product sources: [Bearings Platform Product Overview](../../Bearings_Platform_Product_Overview.docx), [Bearings Project PRD](../../Bearings%20Project%20PRD.docx), [mobile screen map](MOBILE_EXPERIENCE.md), [mobile delivery notes](MOBILE_PLAN.md), [mobile stack ADR](adr/0001-mobile-expo-stack.md), and [backend API README](../backend/README.md).

## What is already in place

- Expo / React Native app foundation, royal-blue and silver visual theme, responsive login screen, bundled fonts, and a development-only customer journey preview.
- Phase 1 is now in progress: customer-only OpenAPI types, the SecureStore session layer, login/setup-code activation, refresh rotation, logout, profile display, and minimum-version check are wired into the app. The backend is not currently listening locally, so live API behavior and iOS/Android device storage still need verification.
- The preview uses synthetic data and does not call the backend. It demonstrates login, catalog search, simulated availability, quote confirmation, history, and sign-out; it is not production authentication or a live quote flow.
- The backend README documents customer set-password/login, rotating refresh, profile, catalog search/detail, availability, quote create/history, and app-version endpoints. Admin endpoints are separate and must not be used by the customer app.
- Backend documentation says B1–B4 are implemented/built. B2–B4 database integration tests still need a separate test database branch; the bearing-number normalizer needs a real catalog sample; email currently uses a fake provider. These are backend verification/integration dependencies, not mobile features.

## First demo — reviewable app walkthrough

Keep the current preview isolated from real authentication. At the product owner's request, customer-facing preview disclaimers are removed; sample-mode behavior and credentials remain documented for developers. Follow [the UI direction](APP_UI_DIRECTION.md). The walkthrough should let a reviewer:

1. Sign in with the sample account and sign out.
2. Search sample bearings and inspect grouped options.
3. Select an option, enter a whole-number quantity, and see simulated Yes/No availability.
4. Submit a sample quote and see its reference in personal demo history.
5. See loading, empty, invalid-input, unavailable, and error states at phone and tablet sizes.

Demo data must remain synthetic. Demo mode must stay disabled in staging and production and make no backend calls. Removing presentation banners does not make the preview a live stock check or quote submission. Do not claim that email was delivered. The first demo is a UI review milestone; live API integration follows it.

## V1 customer features

1. **Activation and sign-in:** username + one-time setup code to set a customer-chosen password; later sign-in with username/password. No public registration or access-request form in V1. Restore the customer session securely, support logout, handle disabled accounts, and honor the backend minimum-version response.
2. **Catalog:** search by bearing number, brand, or supplier; show active bearings with their available options grouped under the bearing number in text cards with themed metadata footers. Use the brand wordmark in the header. Provide brand and bearing-family filters in a sheet beside search with explicit Apply/Reset actions; avoid persistent filter-chip rows. Map filters to the customer API during live integration. Include pagination and useful no-result, loading, offline, and retry states.
3. **Availability:** customer chooses one option and enters a positive whole quantity. The app explicitly requests a check and displays only available / not available in that quantity. A changed quantity or option clears the previous result. Handle the backend’s 429 limit without automatic retry or background re-check.
4. **Quote request:** allow a request after a positive check and support the backend’s current “quote anyway” backorder behavior when unavailable, with clear longer-lead-time wording. Show success only after the API confirms persistence. Preserve the same idempotency key for retries of the same intent.
5. **My requests:** list and view only the signed-in customer’s requests, with reference, bearing/option, requested quantity, date and backorder indication. Provide history search and brand, bearing-type and requested-quantity range filters. Do not show status tabs, badges or progress tracking. Include empty, loading, offline, and error states.
6. **Account:** show the customer’s basic profile, provide sign-out, and show a straightforward support/contact route. No supplier login, payment, checkout, push notification, public catalog, or admin features in the customer app.

### Request history (customer app scope)

My Requests is a searchable record of previous submissions, not a status tracker. Display the reference, bearing number, brand/type, requested quantity, date and request details. Filter by brand, type and an inclusive quantity range. ?Amount? means quantity; the customer response contains no quoted price.

The backend currently contains internal status fields, but the customer app intentionally does not display them or promise workflow updates. Do not add status tabs, badges, timelines or status polling. Pricing and sale follow-up are handled directly with the business.

For live integration, use the customer quote list/detail endpoints and refresh history on entry, pull-to-refresh and after confirmed submission. Keep cached records scoped to the signed-in customer and clear them on logout. Current customer-list filters do not cover brand/type/quantity: do not apply those filters to only one server page. Before release, establish a complete-data filtering strategy within the existing API or coordinate additional server-side filters separately; backend implementation is outside this chat. Demo history uses in-memory synthetic records and resets on reload/sign-out.

## Delivery phases

### 0. Demo polish and UX sign-off

Finish the screen flow and responsive behavior using the existing fixtures and the shared UI direction. Review small iPhone/Android sizes, a larger phone, and tablet. Confirm accessibility labels, keyboard behavior, text scaling, filter apply/reset behavior, and the documented distinction between preview and live operation. Keep mock models separate from API types.

**Done when:** the demo walkthrough is repeatable, understandable without backend access, and preview smoke checks pass.

### 1. API contract and secure identity

Use a non-production backend `/openapi.json` to generate app-local TypeScript types. Implement one typed API transport, normalized `{code, message}` errors, loading/cancellation behavior, SecureStore session persistence, and a single shared in-flight refresh operation. Integrate setup, login, session restore, profile, logout, and minimum-version handling. Remove demo access from all non-development builds.

**Done when:** activation/login/logout and session restoration work on Android and iOS against a non-production API; expired, revoked, disabled, and temporarily offline sessions behave distinctly and safely.

### 2. Catalog and search

Connect catalog search/detail to the customer endpoints. Debounce input, cancel stale requests, and paginate server results without calling admin routes. Map sheet filters to supported server criteria; do not filter only the currently loaded page of a paginated catalogue. Preserve the original user query for display and let the server normalize search.

**Done when:** users can search, browse grouped options, paginate, recover from errors, and never see stock or supplier contact data.

### 3. Availability, quote, and history

Connect explicit availability checks, quote submission, quote detail/history, and history browsing filters. Match backend quantity limits, 429 behavior, backorder policy, and idempotency. Do not auto-submit offline quotes; reconcile an ambiguous result with the same idempotency key when online.

**Done when:** the complete customer flow succeeds on staging, duplicate taps/retries create one request, and account A cannot access account B’s history.

### 4. Pilot and release readiness

Build signed staging binaries and validate on representative physical iOS and Android devices. Verify API environment separation, support/version behavior, privacy-safe crash reporting, app-store metadata, rollback/release procedure, and measured package size. Ship to a small invited pilot before broad distribution.

**Done when:** release checks below pass and the product owner approves the pilot build.

## Security and privacy requirements

- Keep access/refresh credentials only in OS-protected SecureStore; never put them in AsyncStorage, logs, analytics, screenshots, or error reports. Treat the backend’s opaque tokens as opaque values.
- Serialize refresh-token rotation across concurrent requests. Do not blindly retry an ambiguous refresh request. Retain a session during ordinary network failures; clear it on confirmed revocation, logout, or disabled access.
- Use HTTPS for staging/production. Development API URLs are public configuration, not secrets. Do not embed backend credentials or admin credentials in the app.
- Use only `/api/v1/customer` routes from the app. Never call admin endpoints or rely on client-side authorization for access control.
- Never render, store, log, infer, or transmit stock counts. Display only the availability result for the requested quantity. Never expose supplier email/phone or another customer’s data.
- Clear account-scoped query/cache state on logout or account change; cancel in-flight requests for the previous account. Avoid persistent catalog/history caches in V1.
- Keep demo mode development-only and ensure staging/production builds fail closed if demo mode is enabled.
- Scrub tokens, passwords, request bodies, customer identifiers, and quote details from crash/error telemetry. Keep production logs minimal.

## Performance, reliability, and accessibility

- Stay with the current Expo/React Native stack. Add a dependency only for a concrete V1 need; use Expo-compatible versions and avoid large UI, icon, animation, chat, database, or analytics packages without measured value.
- Keep catalog data on the server. Debounce/cancel search, paginate results, cap query-cache retention, and use virtualized lists for long result/history screens.
- Optimize supplied images and fonts; avoid bundled catalog data and duplicate assets. Measure release download/installed sizes on fixed devices and compare after native dependency or asset changes. Investigate unexplained growth rather than setting an unmeasured size promise.
- Availability is a deliberate action, never a background query. Cached availability is not current availability; clear it when option or quantity changes and do not display it as current offline.
- Support current and previous major iOS/Android versions as the initial target. Validate safe areas, keyboard, Android back behavior, touch sizes, screen-reader labels, and system text scaling on devices.
- Use plain user-facing error messages while retaining actionable backend error codes for app logic. Provide retry for safe reads; do not automatically retry availability or quote writes unless using the same idempotency key.

## Verification and release gates

- Every milestone: TypeScript typecheck, lint, Expo dependency check, and focused tests for changed behavior.
- Automated tests: auth/session and refresh concurrency; validation and error mapping; search/pagination; availability reset and 429; quote idempotency/backorder; account cache isolation; no stock/admin/supplier data in customer UI.
- Browser preview smoke tests continue to protect the synthetic demo. Add device end-to-end coverage for activation/login, search, availability, quote, history, logout, and offline recovery before pilot.
- Export and build both Android and iOS. JavaScript export is not a substitute for signed native builds or device testing.
- Test against a staging API and test database, not production. Confirm the backend’s B2–B4 integration checks, real catalog normalization, and transactional email provider/delivery before making real customer-facing commitments. The mobile app may show a quote as submitted when persisted; it must not claim an email was delivered unless the product explicitly surfaces delivery state.
- Keep separate development, staging, and production app identities/API URLs. Roll out to invited users first and retain a tested rollback path.

## Product decisions used by this plan

- Login is username + one-time setup code for first-time password setup, then username/password; no self-registration.
- An unavailable quantity can still be quoted as a backorder, matching the current backend behavior. Confirm the wording with the product owner before pilot.
- Customers see only their own requests. The app does not include WhatsApp, admin, supplier, payment, or public-website workflows.
- OpenAPI is the app/backend contract. Do not hand-copy API models or invent endpoints for features the customer API does not expose.

## Immediate next step

When the backend is reachable, rerun `npm run api:types` against its non-production OpenAPI endpoint and compare the live schema with the source-generated types. Then verify activation, login, refresh, profile, logout, and app-version handling against the running service. Keep the demo runnable independently while this integration is verified.
