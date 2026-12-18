# Bearing Badal Admin

The web administration portal lives independently of `Bearing-Badal-App/` and `backend/`.
Next.js 16.4.3, React 19.3.1, TypeScript, plain CSS, Lucide icons and local DM Sans / DynaPuff
fonts. The customer app's royal blue, white and silver palette is retained.

## Run locally

Requires Node.js 22.13+ (Node 24 LTS is also supported), npm and the existing backend.

```powershell
cd "F:\PrismifyCore\Bearings Project\Bearing-Badal\Bearing-Badal-Admin"
npm.cmd ci
npm.cmd run dev
```

Open **http://localhost:3000**. This checkout has an ignored `.env.local` initialised with a
random session encryption key and `BACKEND_URL=http://127.0.0.1:8000`. Start the backend
separately using [its README](../backend/README.md). No backend files were changed to build
the portal, and no real accounts or stock records are created by the portal's tests.

For a fresh checkout, copy `.env.example` to `.env.local`, then generate a key:

```powershell
Copy-Item .env.example .env.local
node -e "console.log(require('crypto').randomBytes(32).toString('hex'))"
```

Paste that value into `ADMIN_SESSION_SECRET`. `BACKEND_URL` is the API origin (without
`/api/v1`). `APP_ORIGIN` must exactly match the portal origin, including the port. These are
server-only values: do not rename them to `NEXT_PUBLIC_*`. Never commit `.env.local`.

## Sign in

There are **no default admin credentials** and no public admin signup. From the backend
directory, with its virtual environment active, create the first administrator:

```powershell
python -m app.cli create-admin --email owner@example.com --name "Owner Name"
```

The CLI prompts for a password of at least 10 characters. Use that email and password in
the portal. Add `--role staff` to create a staff account instead. The customer demo login
does not grant access to this portal.

**Forgot password?** on the sign-in page emails a reset link (valid 30 minutes) to the admin's
address. The link opens `/reset-password`, where the new password is entered twice. The
backend builds the link from its `ADMIN_PORTAL_URL` setting, so set that to this portal's
address. Signed-in admins and staff can change their password in **App settings**; this needs
the current password. A successful sign-in, reset or change shows an animated tick.

## Available workflows

| Area | Features |
| --- | --- |
| Overview | Live totals for new requests, approvals, approved customers and active bearings; recent requests and account approvals. |
| Customers | Search, access filters and paging; approve accounts; create approved customers; edit contact details and notes; activate/deactivate; reset credentials with a one-time setup-code dialog; revoke all sessions; link/deactivate WhatsApp numbers. |
| Bearings | Search and visibility filters; create/edit/deactivate bearings; view all configurations and stock. |
| Stock & options | Filter by bearing, brand and supplier; create/edit/deactivate options, including city and supplier part number; update exact stock independently. |
| Brands & suppliers | Search, paging, create/edit/deactivate; supplier contact emails with To/Cc and active state. Contact addresses are not quote-notification recipients. |
| Quotes | Search and filter by internal status, customer, supplier, source, reply preference, order/quote type and date; details, status history and email delivery; manual email/WhatsApp reply links; valid status transitions and notes. |
| CSV export | All matching quote pages, up to 10,000 rows; sanitised spreadsheet formula prefixes. Narrow filters for larger exports. |
| Imports | CSV template; CSV/XLSX upload validation; row errors and downloadable report; explicit preview/apply/revert steps and history. Backend enforces validation, transactions and latest-import-only reversal. |
| App settings | Read/change the minimum supported mobile version, with confirmation before forcing updates; change your own password (current password required). |

Administrators can manage all supported resources. Staff can view customers/catalogue and
manage quote requests. Editing, approvals, imports and configuration writes are restricted
by the backend as well as the UI. There is no permanent-delete action.

## Structure and security

| File / folder | What it does and why |
| --- | --- |
| `src/app/layout.tsx`, `globals.css` | Local fonts, common session provider, responsive layout and the shared visual theme. |
| `src/app/login/page.tsx` | Separate email/password admin login; there is no public signup. |
| `src/app/forgot-password/`, `src/app/reset-password/`, `src/features/reset-password.tsx` | Request a reset link by email; set a new password from the link. The proxy forwards only these two public calls, with a field whitelist and size limit. |
| `src/features/change-password.tsx`, `src/components/success-tick.tsx` | Settings password change; the animated success tick used after sign-in, reset and change. |
| `src/app/(workspace)/layout.tsx` | Wraps authenticated pages in the navigation shell. |
| `src/components/shell.tsx`, `brand.tsx` | Desktop sidebar, mobile navigation, profile/logout and the Bearing Badal wordmark. |
| `src/components/session.tsx` | Loads the verified backend profile, handles session expiry/logout and shows operation feedback. |
| `src/components/ui.tsx` | Reusable accessible dialogs, editable forms, searchable/paged reference selectors and tables. |
| `src/app/(workspace)/overview/page.tsx` | Requests real counts and recent activity without manufacturing charts or analytics. |
| `src/features/customers.tsx` | Customer access, approval, account setup/reset and phone management. |
| `src/features/catalog.tsx` | Shared catalogue screens, supplier contacts, configuration forms and separate stock updates. |
| `src/features/quotes.tsx` | Filtered request list, manual reply links, history, allowed status transitions and CSV export. |
| Workspace customer/quote/catalogue route files | Resolve URL parameters and pass them to the corresponding feature screen. |
| `src/app/(workspace)/imports/page.tsx` | Preview-before-write import workflow, error reports and guarded apply/revert operations. |
| `src/app/(workspace)/settings/page.tsx` | Minimum mobile version management and a clear explanation of the current role. |
| `src/lib/api.ts` | Browser request helpers, cancellation, debounced search, formatting and formula-safe CSV generation. |
| `src/lib/server-api.ts`, `src/app/api/[...path]/route.ts` | Server-only token handling and an allowlisted proxy to the existing admin API. |
| `src/lib/types.ts`, `generated.ts`, `scripts/generate-api.mjs` | Use actual backend response types and provide a repeatable regeneration command. |
| `next.config.ts` | Local project boundary, security headers and disabled development overlay. |
| `package.json`, lockfile, TypeScript/ESLint config | Independent, reproducible toolchain. ESLint 9 matches the peer ranges of Next's current bundled plugins. |
| `tests/` | Isolated contract backend and browser regression suite; never connects to the application database. |
| `.env.example`, `.gitignore` | Document server configuration while excluding real secrets, dependencies and build/test output. |

- `src/app/`: routes, shell, login, imports and settings.
- `src/features/`: customer, catalogue and quote workflows.
- `src/components/`: session provider, dialogs, tables, forms, lookup selectors and branding.
- `src/lib/generated.ts`: generated backend OpenAPI types. `types.ts` exposes admin models.
- `src/lib/server-api.ts`: same-origin server proxy. An allowlist limits routes and methods.
  Bearer and refresh tokens stay in an AES-256-GCM encrypted **HttpOnly, SameSite=Strict**
  cookie, marked Secure in production. Neither token is returned to browser JavaScript or
  stored in localStorage. Mutations require an exact Origin match and a custom header.
- Access-token expiry triggers refresh; concurrent rotations are deduplicated per Node
  process, with a short replay window. Backend errors and permissions remain authoritative.
- API responses are not cached. Network requests have deadlines. Form values render as
  text; setup codes appear only in memory and are cleared when the dialog closes.
- Stock counts are confined to this admin frontend and the existing admin API.

For v1, deploy as **one Node server process** behind HTTPS. Before horizontally scaling
the portal, move refresh deduplication to a shared lock/result store so two instances
cannot rotate the same token independently. All instances must share the session key.
Set the actual HTTPS `APP_ORIGIN` and production backend origin. Configure trusted proxy/IP
forwarding with the backend team: requests currently originate from the portal server, so
the backend's IP login-limit bucket is shared by portal users. Review a nonce-based full
CSP when final hosting is selected; current headers prevent framing, MIME sniffing,
cross-origin form actions and object embedding.

## Backend gaps / release handoff

- No general audit-log listing, analytics or email-resend endpoint exists yet; the portal
  exposes the supported request history and delivery records without fake actions.
- The backend currently only implements fake email delivery. Portal status changes and
  reply links do not send transactional email. Configure a real provider with the backend team.
- The requested customer approval period is five days; the backend default remains seven.
  The portal displays server access state/deadlines. `TRIAL_DAYS=5` and existing-account policy
  need agreement with the backend developer before launch.
- Supplier email addresses remain contacts. Quote notifications go to the business inbox.
- A live backend/database login has not been verified in this checkout. Local port 8000 was
  unavailable during implementation; tests use an isolated contract fixture, not Neon.

## Checks

```powershell
npm.cmd run typecheck
npm.cmd run lint
npm.cmd run build
npm.cmd run test:e2e
```

The browser suite starts its own fixture backend and portal on ports 3102 / 3101, checks
real browser interactions through the server proxy, and stops both when finished. It covers
login/rotation, cookie and CSRF protection, role enforcement, approvals/setup codes, stock,
request status/history, paginated CSV, import validation/apply/revert, settings and mobile
navigation. It uses installed Chrome/Edge or Playwright Chromium; set `PREVIEW_BROWSER_PATH`
for another Chromium executable. Test screenshots and logs are ignored under `.qa/`.
These tests validate the frontend contract; they do not replace backend/database tests.

To regenerate API models from a running development backend:

```powershell
$env:BACKEND_URL="http://127.0.0.1:8000"
npm.cmd run api:types
```

Alternatively set `OPENAPI_SCHEMA_FILE` to an exported schema. Do not use production API
credentials for generation. Font licences are included beside the local font files.
