# Mobile delivery plan

Date: 13 October 2026
Status: Demo ready; live identity/session code is wired and awaiting validation against a running non-production backend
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
The current backend plan reports B1/B2 done and B3/B4 built. B2-B4 database integration tests
still need a separate Neon test branch; B3's number normalizer needs a real catalog sample;
email uses the fake provider until the provider is selected. The backend was not listening
during mobile auth work, so live requests and backend tests were not run in that pass.

| Capability | Code state | Mobile consequence |
|---|---|---|
| Customer login, set-password, refresh, logout | Implemented | Build against the real existing schemas |
| `/customer/me`, public `/customer/app-config` | Implemented | Profile/session restore and minimum-version handling can start |
| Admin catalog, brands, suppliers, stock, import preview/apply/revert | Implemented | Useful for loading catalog data; never use admin routes from customer mobile |
| Stock-safe customer schemas, search/detail | Implemented in B4 | Integrate offset/limit APIs; no stock or supplier contacts are returned |
| Availability checks and anti-probing limits | Implemented in B4 | Explicit action; handle 429 and do not auto-retry or refetch |
| Quotes, history, status, idempotency | Implemented in B4 | Integrate customer routes; handle backorders and idempotent replay |
| Quote email outbox | Implemented with fake sender | Quote persistence is real; fake sender does not deliver email |
| WhatsApp | Module/integration placeholders | Separate backend phase; no bot SDK in the app |

The source files are one directory above the repository, inside `Bearings Project`:
`Bearings_Platform_Product_Overview.docx` and `Bearings Project PRD.docx`. Both were read.
The overview's Q2/Q3 remain product questions; the implemented backend currently resolves
these as quote anyway with `is_backorder: true`, and direct contact for access. Authentication
is username + one-time setup code + customer-chosen password. The app must reflect the
implemented backorder behavior unless the product owner changes that backend decision.

The PRD's proposed JWT/NestJS/Redis stack differs from the repository's later implemented
decisions. Use the repository contracts. Additional PRD requests such as variant-letter search,
flexible spec attributes, catalog Excel export and near-real-time sync are not all covered by
the current API. Keep them visible as scope gaps; do not invent mobile-only implementations.
The real workbook is needed to settle whether a family number and suffix denote one bearing
or distinct bearings; keep client search formatting out of domain normalization.

## M1: Live identity and API client

1. Export the current backend OpenAPI schema from the non-production `/openapi.json` and
   generate types; do not hand-copy API types or expose OpenAPI in production.
2. Implement the request/session layer with SecureStore, serialized refresh rotation,
   cancellation and normalized errors. The selected TanStack Query and form libraries are
   not yet installed in the current app package; add only what this milestone uses.
3. Connect login, set-password/reset, session restoration, account/profile, logout
   and minimum-version screen against the live B2 endpoints. No public sign-up screen.
4. Keep the demo explicitly development-only and separate from live session state; avoid
   allowing demo mode into staging/production.
5. Test concurrent 401s, stale-token responses, rotated-token persistence failure, definitive
   revocation vs offline errors and cache isolation on account changes. Validate device startup,
   text scaling, keyboard and edge-to-edge layout.

Development prerequisites: a portable Node 24.21.0/npm 11.19.0 toolchain was installed for the app,
without replacing system Node. See the app README to activate it. Signed EAS/iPhone builds need the owner's Expo and
Apple developer accounts; store distribution also needs Google Play access. Account linkage,
cloud builds and publication were not performed during this review.

## M2: Customer catalog, availability and quotes

The current branch has the B4 customer routes and schemas. Generate client types from its
OpenAPI contract. Track these API/product constraints during integration:

- Search/detail, filter choices, sorting, pagination and active-only visibility.
- Explicit availability payload, quantity upper bound, 429 behavior and backorder policy.
- Quote create/detail/history, status fields, snapshots and idempotent replay semantics.
- Atomic quote/outbox persistence and private per-customer access.

The implementation uses offset/limit, not cursor pagination. Search accepts brand and supplier
UUID filters, but there are no customer endpoints that list filter choices; do not call admin
routes from the app. Build filter choices from returned catalog data for now, or request an
explicit customer endpoint in the backend workflow if product review requires a complete list.
Availability false is not a quote blocker: quote creation rechecks stock and can create a
backorder with `is_backorder: true`. The UI must explain that outcome and longer lead time.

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
