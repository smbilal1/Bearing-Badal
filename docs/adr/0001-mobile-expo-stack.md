# ADR 0001: Customer mobile app with Expo and React Native

Date: 11 October 2026
Status: Selected baseline; implementation and device validation pending
Scope: `Bearing-Badal-App/`, Android and iOS customer app

## Context

The product needs invite-only login, grouped bearing search, option selection, a quantity
availability check, quote submission and personal quote history. It has no checkout, payments,
supplier portal or stock management in the customer app. Scale is hundreds of customers and
tens of thousands of options, with server-side search and pagination.

Reviewed sources:

- `docs/REQUIREMENTS.md`, `docs/ARCHITECTURE.md`, `docs/DATABASE.md`.
- `backend/BACKEND_PLAN.md`, backend README, implementation, migrations and relevant tests.
- `../../Bearings_Platform_Product_Overview.docx`, dated 31 August 2026.
- `../../Bearings Project PRD.docx`, also dated 31 August 2026.

The PRD contains earlier proposals for NestJS, JWT and Redis. The implemented FastAPI,
opaque rotating tokens and Postgres shared state take precedence for integration. The product
overview agrees with the current core journey. Its Q2 (quote while unavailable) remains a
business decision; the backend plan assumes backorders are allowed. Do not hard-code that
assumption into the client before the B4 API contract settles it.

## Decision

Use Expo SDK 57 with its matching React Native and React versions, TypeScript in strict mode,
Expo Router, TanStack Query and OS secure token storage. Keep FastAPI and Neon as the backend.
Use Expo Continuous Native Generation (CNG), development builds and EAS Build/Submit.

This is an engineering selection for this product, not a claim that any framework guarantees
zero regressions or a particular application size. Native release builds on both platforms
are the validation gate.

### Version baseline

These versions were verified against official documentation, npm registry metadata and
`expo@57.0.27/bundledNativeModules.json` on the decision date. Recheck patches at scaffolding;
keep the SDK 57 compatibility family and commit the resolved lockfile.

| Component | Selected version | Reason |
|---|---|---|
| Expo | **57.0.27** | Stable patched SDK 57 baseline, including the documented Hermes fixes and scene support backport |
| React Native | **0.86.3** | Exact version selected by that Expo package |
| React | **19.2.3** | Expo compatibility version; do not independently upgrade to React 19.3 |
| TypeScript | **5.9.3** | Mature compiler; `openapi-typescript@7.13.0` declares TypeScript 5.x as a peer |
| Node.js | **24.21.0 LTS** | Supported by RN 0.86.3; use the same patch locally, in CI and EAS profiles |
| Package manager | **npm 11.19.0** | Comes with the selected Node release; use `package-lock.json` and `npm ci` |
| Expo Router | **~57.0.25** | SDK-selected routing package; resolve a patch in the lockfile |
| TanStack Query | **5.104.1** | Server data cache, pagination, cancellation, mutation state and invalidation |
| React Hook Form | **7.89.0** | Form state for login, activation and quantity entry; avoid today's newly published 7.90.0 initially |
| OpenAPI type generation | **openapi-typescript 7.13.0** | Development dependency; generated types have no runtime code |
| HTTP client | **openapi-fetch 0.17.0**, native `fetch` | Typed REST calls through one authentication/error wrapper |

Expo-managed modules below are compatibility ranges from the same Expo manifest. Install
them with `npx expo install`, then retain exact resolved versions in the lockfile:

| Module | SDK 57 range | Use |
|---|---|---|
| `expo-secure-store` | `~57.0.4` | Session credential storage |
| `expo-network` | `~57.0.2` | Online state for TanStack Query |
| `expo-crypto` | `~57.0.3` | Random UUID for a quote's idempotency key |
| `expo-dev-client` | `~57.0.19` | Development builds |
| `react-native-safe-area-context` | `~5.7.0` | Insets and edge-to-edge layout |
| `react-native-screens` | `~4.26.0` | Native screen integration |
| `expo-build-properties` | `~57.0.22` | Native build configuration; scene support when building with Xcode 27 |
| `jest-expo` | `~57.0.5` | Development-only test preset |
| `expo-updates` | `~57.0.25` | Add when configuring staged OTA releases |

Use Expo's standard New Architecture and Hermes configuration. Do not opt into experimental
worklets bundle mode. If navigation or an actual interaction requires Reanimated/Worklets,
use Expo's selected versions (4.5.1 / 0.10.1), rather than installing them preemptively.
Keep the required dependencies of the chosen Router APIs even when pruning template packages.

SDK 57 was released on 30 June 2026. Its later patches fix the Hermes memory and development
startup regressions. Expo's currently published reference lists SDK 57 as the stable baseline;
SDK 58's release page is a beta announcement. Reassess SDK 58 after stable release and
validation of our dependencies, rather than adopting a beta for the initial product.
[Expo SDK 57 release notes](https://expo.dev/changelog/sdk-57),
[SDK 58 beta](https://expo.dev/changelog/sdk-58-beta).

### Platform support

The SDK 57 documented framework floors are Android 7+ and iOS 16.4+, with Android compile/target
API 36 and Xcode 26.4+ for iOS builds. These are framework compatibility floors, not a promise
to test every old device. Product launch validation must cover the current and previous major
Android/iOS versions, plus representative older supported devices. This meets the intended
NFR-10 policy while retaining useful older-device reach.
[Expo compatibility matrix](https://docs.expo.dev/versions/latest/).

If the iOS build image uses Xcode 27, enable `ios.enableSceneSupport` in the
`expo-build-properties` plugin, using Expo 57.0.23 or newer and the compatible plugin containing
that option. Verify cold start, foreground/background transitions and deep links on iOS 27.
Pin a tested EAS build image; do not silently follow a changing `latest` image.
[Expo scene lifecycle guide](https://github.com/expo/fyi/blob/main/ios-scene-lifecycle.md#staying-on-sdk-57-with-xcode-27).

Android builds and development work can run locally on Windows. iOS native builds use EAS
cloud macOS builders, or a Mac with Xcode; Windows cannot run the iOS simulator. Use a physical
iPhone for the Windows-based development workflow.

### UI and state

- Use React Native primitives, `StyleSheet`, a small set of design tokens and reusable
  accessible components. Prefer stable Router stack/tab APIs. SDK 57 app code uses Router
  entry points, not external `@react-navigation/*` imports.
- Start with `FlatList` for paginated results and history. Add FlashList only if measured
  scrolling performance warrants it. The catalog stays on the server.
- TanStack Query owns server data; React state owns screen state; a small Context owns session
  status. Keep session credentials in the session service, outside query data. Add Zustand
  only if shared client state becomes substantial. Do not duplicate query data in a store.
- Use React Hook Form with small validation functions matching the actual API constraints.
  Add schema validation only when complex forms justify it. Numeric keyboards are an aid;
  still validate positive whole numbers and the server-defined upper bound.
- English initially, matching the backend plan. Keep copy in one place and layouts compatible
  with text scaling and future RTL; add translation dependencies when Urdu is in scope.

[Expo Router reference](https://docs.expo.dev/versions/latest/sdk/router/).

### API and session reliability

The OpenAPI schema is the only shared contract (R-REPO-2/3). Generate types into `Bearing-Badal-App/` from
an exported, versioned schema; no Python imports or shared source packages across deliverables.
Production disables `/openapi.json`, so export from the backend build/development process.
Do not invent types for customer endpoints that have not been implemented.

Put typed requests behind one transport/session layer:

1. Store the issued token pair and expiries as one small SecureStore record, replacing that
   record after rotation. Never use plain AsyncStorage for credentials or decode opaque tokens
   as JWTs. Handle storage failures before reporting authentication success.
2. Share one in-flight refresh promise across all requests. Refresh before expiry or once on
   `invalid_token`; other callers await the same operation. Requests failing with an old access
   token should use an already refreshed token before initiating another refresh. Replay a
   request at most once. Never apply the refresh wrapper recursively to auth endpoints.
3. Do not automatically retry a refresh POST after an ambiguous network timeout: the server
   may already have consumed the token. The backend refuses reused tokens, including during
   its grace window, rather than returning the replacement pair. This can require login again;
   a future idempotent refresh/recovery protocol needs an explicit backend change.
4. An unavailable network is not proof of revocation. Retain the saved session during ordinary
   connectivity errors. Clear credentials and account caches on definitive refresh rejection,
   logout or confirmed loss of access; cancel old-account requests before another login.
5. Branch on `{code, message}`; validation errors may additionally carry `details`. Honor 429
   without automatically retrying availability checks. Wire Query's `onlineManager` to
   `expo-network` and its `focusManager` to React Native `AppState`.

Customer refresh sessions expire after 90 days without renewal; "stay logged in" is not an
indefinite guarantee. Keychain persistence across iOS reinstall differs from Android, so
session restoration always validates against the server.
[SecureStore behavior](https://docs.expo.dev/versions/latest/sdk/securestore/),
[TanStack Query on React Native](https://tanstack.com/query/latest/docs/framework/react/react-native).

Availability is an explicit mutation, not a focus/reconnect query: never trigger automatic
quantity probes. Changing option or quantity invalidates the previous result. An offline UI
must not present an earlier Yes as current availability.

For each confirmed quote intent generate one idempotency key and keep it through double taps,
401 replay and network retries. A changed payload is a new intent. Disable the button while
submitting, but rely on backend idempotency for correctness. Persist a minimal pending intent
before sending if retry must survive process death; retain the same key after an ambiguous
response and reconcile online. Do not auto-submit queued quotes when connectivity returns.
Show success only after persistence is acknowledged; it does not mean email was delivered.

### Size and scalability controls

- Install only modules used by the product. No camera, maps, payments, chat SDK, embedded
  browser, Skia, local catalog database or notification SDK in the initial feature set.
- Keep spreadsheet parsing, email delivery and WhatsApp entirely in the backend. Customer
  mobile code never calls admin endpoints and never receives raw stock or supplier contacts.
- Use system fonts initially and small optimized assets. Avoid importing entire icon families
  for a handful of symbols. Do not bundle catalog exports or large sample datasets.
- Use server pagination, debounced search and cancellation. Cap cached search pages and query
  retention so memory does not grow with every search. No persisted customer query cache in v1.
- Track JavaScript bundle contribution with Expo Atlas, and separately track actual Android
  per-device download/installed size and iOS thinned size. A debug APK, raw AAB or IPA size is
  not the customer's store download size. Establish the release baseline before promising MB.
- Proposed review thresholds: investigate any unexplained >10% JS bundle growth or >5 MB
  store download growth on the same reference device/build configuration. These are review
  triggers, not measured launch results or absolute size guarantees.

[Expo bundle analysis](https://docs.expo.dev/guides/analyzing-bundles/),
[Understanding app size](https://docs.expo.dev/distribution/app-size/).

### Build, testing and release

Keep `Bearing-Badal-App/` independently buildable with its own package file, lockfile, app config and
path-filtered CI. CNG regenerates native projects from config/plugins; avoid manual changes
to generated files. Custom native code remains possible through modules/plugins later.
[CNG](https://docs.expo.dev/workflow/continuous-native-generation/).

Use separate development, staging and production app identities and API URLs. `EXPO_PUBLIC_`
values are public configuration, never secrets. EAS development builds are the normal workflow;
production builds are Android AAB and iOS store/TestFlight builds.
[Production builds](https://docs.expo.dev/deploy/build-project/).

CI: strict type check, Expo lint, Expo dependency validation/Doctor, meaningful Jest tests
using `jest-expo` and React Native Testing Library, and production JS exports for both
platforms. Device E2E with Maestro covers activation/login, rotation, search/check/quote/history,
double submit and offline recovery before launch. Native staging builds validate plugins,
permissions, keyboard, safe areas, hardware back, accessibility and real API connectivity.
Resolve test-tool patches against their peer requirements during scaffolding.

Add Sentry before the pilot, with credentials, request bodies and customer data scrubbed;
disable replay initially. Add push notifications when a backend device-token and notification
contract exists. For OTA releases, use separate channels, fingerprint runtime compatibility,
staged promotion and rollback. Native dependency changes require new store binaries.
Force-update checks compare numeric semantic version parts using the existing
`min_mobile_version` endpoint; connectivity failure shows retry/offline state rather than
falsely claiming the app is outdated.
[Update runtime compatibility](https://docs.expo.dev/eas-update/runtime-versions/).

## Consequences and alternatives

- Expo fits this REST-driven app and reduces native build/upgrade work while allowing native
  extensions. Flutter and separate native apps are viable but do not match the requested React
  Native direction or improve this product enough to justify a different ecosystem.
- SDK 55 has broader old-iOS support, but is an older baseline. SDK 56 has documented Hermes
  regressions. Patched SDK 57 is the preferred compromise; SDK 58 adoption follows a tested
  stable release rather than its beta.
- A UI suite, NativeWind or Expo UI can be reconsidered for specific components. A small
  primitive-based design system keeps initial native dependencies and platform differences
  easier to inspect.
- Client caching improves responsiveness but cannot replace server authorization or make stock
  checks authoritative offline. More customers primarily scale API/database load, rather than
  the installed application binary.
- This ADR selects mobile only. Admin/public web selection remains separate; the PRD's Next.js
  suggestion should be evaluated when that deliverable is scoped.

## Next work

Follow [MOBILE_PLAN.md](../MOBILE_PLAN.md). The app foundation and live authentication can start
with B2. Customer catalog, availability, quote creation and history integration require B4.
