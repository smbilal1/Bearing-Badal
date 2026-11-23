# Bearing Badal — Agent Handover

Updated: 23 November 2026  
Repository: `Bearing-Badal` (the multi-project workspace may contain sibling repositories; this file applies only to this repository).

## Purpose

Bearing Badal is a bearings search and quote-request platform for industrial customers. It currently has three independently runnable deliverables:

- `backend/`: FastAPI API, database migrations, admin/customer APIs and background outbox worker.
- `Bearing-Badal-App/`: Expo / React Native customer application for Android and iOS (with a browser preview for the demo).
- `Bearing-Badal-Admin/`: Next.js administration portal for staff workflows.

The API contract is the integration boundary. Keep each deliverable independently buildable; do not import code across the backend, app and admin portal. See [architecture](docs/ARCHITECTURE.md), [requirements](docs/REQUIREMENTS.md) and [database design](docs/DATABASE.md).

## Start here

1. Read the README for the area you will change: [backend](backend/README.md), [customer app](Bearing-Badal-App/README.md), or [admin portal](Bearing-Badal-Admin/README.md).
2. Read [app V1 plan](docs/APP_V1_PLAN.md), [backend audit](docs/APP_BACKEND_AUDIT.md), and [admin portal plan](docs/ADMIN_PORTAL_PLAN.md) when working across boundaries. These plans capture product decisions and known API gaps.
3. Read the local [app instructions](Bearing-Badal-App/AGENTS.md) or [admin instructions](Bearing-Badal-Admin/AGENTS.md) before editing those workspaces. The mobile app instructions require consulting the versioned Expo docs before changing Expo/React Native APIs; the admin instructions require reading the installed Next.js docs before using Next APIs.
4. Check `git status` before editing. There is a large existing, uncommitted worktree (snapshot below). Preserve it; do not reset, clean, or overwrite unrelated user changes.

## Current repository state

This handover was prepared from source and documentation inspection. No tests, migrations, or live services were run for this documentation task. The working tree already contains extensive changes that are not part of this handover:

- Customer app files and docs have modifications, including auth, search/home, details, requests, account, API types and preview checks.
- New customer app files include signup, a quantity picker, customer API helpers and a quantity smoke script.
- `Bearing-Badal-Admin/` and `docs/ADMIN_PORTAL_PLAN.md` are untracked in Git at this snapshot; their presence in the workspace does not mean they are committed or deployed.
- `docs/APP_BACKEND_AUDIT.md` is also untracked at this snapshot.
- The root README had existing edits before this handover; this change only adds a link to this file.

The revised app plan describes a target journey and remaining backend dependencies; it is not proof that every item is already implemented. Inspect the actual code and run the relevant checks before claiming a feature is complete. Do not assume a live Neon database, email provider, WhatsApp integration, signed native build, or deployed admin portal is available.

## Product and non-negotiable rules

- Customers search bearings, check availability for a requested quantity, and ask for a quote. This is not checkout, payment, or a guaranteed delivery date.
- **Never expose stock counts to customers.** Customer-facing APIs and UI may show only whether the requested quantity is available. Stock is admin-only (BR-1).
- Customers see only their own requests (BR-5). Enforce ownership on the server/repository, not just in the UI.
- Search should not fetch the full catalogue for an empty query. Avoid invented filter data or assuming brand, supplier, city and customer location are interchangeable.
- Unavailable quantities can become an order request only after explicit customer consent. The backend rechecks stock at quote creation.
- Quote submission uses `Idempotency-Key`; preserve it for retries of the same intent and create a new key when the option, quantity or reply choice changes.
- No default admin account or public admin signup. Create admin users with the backend CLI.
- Email currently has a fake adapter only; a real provider and worker configuration are release dependencies. Do not claim signup codes or quote notifications reach real inboxes until verified.
- Do not put credentials, `.env` values, tokens, or verification codes into source control, logs, or this handover.

## Current app/backend boundary and known gaps

The current server contract and mobile plan do not line up completely. Before extending live app integration, inspect the generated schema in `Bearing-Badal-App/src/features/api/generated.ts` and the backend routers/schemas. The app audit records these known issues:

- Backend trial default is seven days; the revised app scope calls for five. Decide how existing accounts are handled, then change and test the server policy before relying on five-day access.
- Backend signup includes email verification. Real email delivery is not configured; the fake provider is for development only.
- Search result grouping and app card identity differ. Preserve exact bearing/brand/option identity and do not silently choose between suppliers or types.
- Result-scoped city/company filters and their complete-result facet data need backend support and agreed field semantics. Do not synthesize live filter choices from only one page.
- Availability has server anti-probing budgets (documented as 10 checks per option per day and 200 per customer per day; quote rechecks count). Debounce settled quantity changes, cancel/ignore stale requests, and never bypass limits.
- Quote and signup notifications need a real email adapter plus a running outbox worker before pilot.
- Integration tests require a separate Neon test branch via `TEST_DATABASE_URL`; never point destructive integration tests at the application database.
- Existing audit test failures on Windows were traced to missing timezone data (`ZoneInfoNotFoundError`); see [backend audit](docs/APP_BACKEND_AUDIT.md). Re-run in a supported environment before treating those tests as passing.

For detailed evidence, requirements, and the revised mobile journey, use [APP_BACKEND_AUDIT.md](docs/APP_BACKEND_AUDIT.md), [APP_V1_PLAN.md](docs/APP_V1_PLAN.md), and [MOBILE_PLAN.md](docs/MOBILE_PLAN.md). Some older planning sections and original product notes are historical and may be superseded by later dated scope decisions.

## Development setup

### Backend

Requires Python 3.12+, a virtual environment, and Neon Postgres URLs. Follow [backend README](backend/README.md); do not copy secrets into chat or commit `.env`.

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env   # fill pooled and direct URLs locally
alembic upgrade head
uvicorn app.main:create_app --factory --reload
```

Run the outbox worker in a separate terminal when needed:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.workers.outbox_worker
```

### Customer app

Use Node 24.21.0 and npm 11.19.0 as specified by the app README, `.nvmrc`, `package.json`, and EAS config. From `Bearing-Badal-App/`, run `npm.cmd ci`. `npm.cmd run preview` starts the synthetic browser demo; it does not call the backend or send messages. The normal development client is `npm.cmd start`. Backend API URL configuration and device-network notes are in the app README.

### Admin portal

Use Node 22.13+ (Node 24 LTS is supported). From `Bearing-Badal-Admin/`, run `npm.cmd ci` and `npm.cmd run dev`, then open `http://localhost:3000`. Configure `.env.local` using `.env.example` and the portal README. Start the backend separately. Admin credentials are created via `python -m app.cli create-admin`; there are no default credentials.

## Verification commands

Run only the checks relevant to the change; do not run database integration tests without confirming `TEST_DATABASE_URL` points at an isolated Neon branch.

Backend, from `backend/` with its venv active:

```powershell
ruff check .
ruff format --check .
mypy app tests
lint-imports
pytest -rs
```

Mobile app, from `Bearing-Badal-App/`:

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run check:dependencies
npm.cmd run test:preview
```

Admin portal, from `Bearing-Badal-Admin/`:

```powershell
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

Read each workspace README for test scope and caveats. Passing a frontend fixture suite does not prove live API, database, provider, or device behavior.

## Recommended next work

1. Inspect the current diff and establish which app changes are intentionally in progress before changing them.
2. Complete and verify the revised customer demo journey, keeping it isolated from backend calls; review signup, result identity, quantity settling and quote-consent behavior.
3. Align app auth/API types with the actual OpenAPI contract; regenerate from a development schema rather than hand-editing generated types.
4. Coordinate backend decisions for five-day access, filter facets/city semantics, timezone test dependencies, and real email delivery. Verify migrations only on a separate test database.
5. Verify the new admin portal against a migrated development backend and a real CLI-created admin; keep status clear about fixture tests versus live integration.
6. Before a pilot, test signed Android/iOS builds on devices and verify real email delivery, access expiry/approval, stock privacy, request idempotency, and account isolation.

Treat this file as a navigation aid, not authority over newer product decisions. If code, API schema, and documents disagree, preserve safety invariants above, identify the discrepancy, and update the relevant plan with evidence rather than silently guessing.
