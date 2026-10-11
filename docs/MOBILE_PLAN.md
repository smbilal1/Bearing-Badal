# Mobile delivery plan

Date: 11 October 2026
Status: Foundation and development-only screen demo ready in `Bearing-Badal-App/`; live identity is the next integration milestone
Stack: [ADR 0001](adr/0001-mobile-expo-stack.md)

Foundation checks: strict TypeScript, lint, SDK dependency validation, 21/21 Expo Doctor checks
and Android/iOS production JS exports passed. EAS profiles and local-backend setup instructions
are present; signed native builds and device validation remain pending. See
[app README](../Bearing-Badal-App/README.md) and [screen map](MOBILE_EXPERIENCE.md).

While the backend is unavailable, `npm run preview` runs a synthetic customer journey with
login/setup, search/filtering, option/quantity checks, simulated availability and quotes,
history and sign-out. Browser smoke validation covers the journey and asserts no backend
requests. This advances screen review only; it does not complete live authentication, stock,
quote persistence or notification milestones. Demo models are UI fixtures, not API contracts.

## Repository findings

The backend implements the documented async modular monolith: HTTP routers call services,
repositories contain SQL, and the database is Neon/Postgres through SQLAlchemy/asyncpg.
The checked-in backend plan reports B1/B2 done and B3 built, with Neon integration validation
and a real catalog sample still pending. This review did not run backend tests or verify CI.

| Capability | Code state | Mobile consequence |
|---|---|---|
| Customer login, set-password, refresh, logout | Implemented | Build against the real existing schemas |
| `/customer/me`, public `/customer/app-config` | Implemented | Profile/session restore and minimum-version handling can start |
| Admin catalog, brands, suppliers, stock, import preview/apply/revert | Implemented | Useful for loading catalog data; never use admin routes from customer mobile |
| Stock-safe catalog schemas and search repository | Implemented | Useful groundwork, but customer HTTP routes/service are still absent |
| Customer catalog search and detail endpoints | Planned B4 | Settle pagination/filter/sort contract before integrating screens |
| Availability checks and anti-probing limits | Planned B4 | Explicit quantity action; no auto-refetch or automatic retry |
| Quotes, history, status, quote idempotency | Planned B4 | Required before completing the customer journey |
| Outbox email delivery | Worker currently does housekeeping only | Successful quote persistence must not imply email has arrived |
| WhatsApp | Module/integration placeholders | Separate backend phase; no bot SDK in the app |

The source files are one directory above the repository, inside `Bearings Project`:
`Bearings_Platform_Product_Overview.docx` and `Bearings Project PRD.docx`. Both were read.
The overview's Q2/Q3 remain product choices. Working defaults from REQUIREMENTS/BACKEND_PLAN
are backorder quotes and direct contact for access; authentication is already implemented
as username + one-time setup code + a customer-chosen password.

The PRD's proposed JWT/NestJS/Redis stack differs from the repository's later implemented
decisions. Use the repository contracts. Additional PRD requests such as variant-letter search,
flexible spec attributes, catalog Excel export and near-real-time sync are not all covered by
the current API. Keep them visible as scope gaps; do not invent mobile-only implementations.
The real workbook is needed to settle whether a family number and suffix denote one bearing
or distinct bearings; keep client search formatting out of domain normalization.

## M1: Foundation and live identity

1. Recheck selected patch versions and create `Bearing-Badal-App/` on the SDK 57 family. Use strict
   TypeScript, npm lockfile, Router, design tokens and independent path-filtered CI.
2. Configure development/staging/production identities, public API URLs, safe areas and
   development builds. Align local/CI/EAS Node and build images; configure scene support when
   using Xcode 27. Identify an Android device and physical iPhone for validation.
3. Export the actual backend OpenAPI schema, generate types and implement the request/session
   layer with SecureStore, serialized rotation, cancellation and normalized errors.
4. Implement login, activate/reset password, session restoration, account/profile, logout
   and minimum-version screen against the live B2 endpoints. No public sign-up screen.
5. Test concurrent 401s, stale-token responses, rotated-token persistence failure, definitive
   revocation vs offline errors and cache isolation on account changes. Validate real-device
   startup, text scaling, keyboard and edge-to-edge layout.

Development prerequisites: a portable Node 24.21.0/npm 11.19.0 toolchain was installed for the app,
without replacing system Node. See the app README to activate it. Signed EAS/iPhone builds need the owner's Expo and
Apple developer accounts; store distribution also needs Google Play access. Account linkage,
cloud builds and publication were not performed during this review.

## M2: Customer API contract and search

The separate backend workflow must deliver the relevant B4 customer APIs and their OpenAPI contract.
Track the following integration dependencies here; do not implement backend changes in this chat:

- Search/detail, filter choices, sorting, pagination and active-only visibility.
- Explicit availability payload, quantity upper bound, 429 behavior and backorder policy.
- Quote create/detail/history, status fields, snapshots and idempotent replay semantics.
- Atomic quote/outbox persistence and private per-customer access.

The backend plan mentions cursor pagination; the current repository search uses offset/limit.
Choose and publish one customer API contract. The mobile client follows it, rather than
assuming the plan is an implemented schema. Brand/supplier filter-choice endpoints also need
an explicit customer contract; admin endpoints are not a substitute.

Implement debounced cancellable search, paginated results, bearing detail and option selection.
Keep original bearing text for display and send the user's search to the server. Add loading,
empty, error and offline states. Use development fixtures only behind an explicit mock mode.

## M3: Availability, quotes and history

Implement quantity validation and explicit Yes/No availability. Clear the result when quantity
or option changes. Quote submission preserves one idempotency key across retries and app
restart where needed; never auto-submit an offline intent. Render a reference only after the
server acknowledges persistence. Show the backend's current status and quote snapshots in
personal history/detail; refresh status on appropriate focus/reconnect events.

Tests cover double taps, response loss followed by same-key retry, availability changing
between check and submit, 429 without extra probes, account deactivation, account isolation
and offline restoration. Confirm customers never receive stock figures, supplier contact
details or admin fields. Customer-entered requested quantities remain valid displayed data.

## M4: Pilot and release

- Validate native release builds on current/previous major iOS and Android, plus representative
  older supported hardware; measure startup, scrolling, memory and keyboard behavior.
- Establish Android per-device download/installed size and iOS thinned-size baselines. Compare
  subsequent native dependencies/assets against ADR review thresholds.
- Add scrubbed error tracking, staged distribution, store metadata, support/contact details,
  tested minimum-version behavior and OTA rollout/rollback if enabled.
- Exercise the entire journey against staging, including a provider outage that retains the
  quote and later delivers the emails. Complete required backend integration/load checks.

Later additions: push status notifications, Urdu/RTL, richer specs, multi-user companies and
the separate public website. Each gets its own API/product contract before mobile dependencies.

## Suggested app layout

```text
Bearing-Badal-App/
  src/
    app/                    # Router layouts/routes; thin screen composition
    features/
      auth/                 # login, activation, session state
      catalog/              # search, bearing detail, option selection
      availability/         # explicit quantity check
      quotes/               # submit, history, detail
      account/              # profile, logout, support
    components/             # small accessible shared UI
    theme/                  # colors, spacing, typography
    lib/
      api/                  # transport, generated OpenAPI types, errors
      session/              # SecureStore and refresh coordinator
      query/                # QueryClient, online/focus wiring
    config/                 # public environment configuration
  tests/
  .maestro/                 # device E2E journeys
  app.config.ts
  eas.json
  package.json
  package-lock.json
```

Feature modules own screens/hooks and call the shared API layer. Route files do not implement
authentication or business rules. The server remains authoritative for access, availability,
stock privacy, quote state and notification routing.
