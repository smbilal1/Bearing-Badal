# Bearings Search & Quote Platform — Requirements

| | |
|---|---|
| Version | 0.1 (draft for review) |
| Source | *Bearings Platform Product Overview* (31 Aug 2026) |
| Status | Mobile stack selected: **Expo/React Native** ([ADR 0001](adr/0001-mobile-expo-stack.md)); frontend pending; backend and DB decided |

Architecture and design patterns: see [ARCHITECTURE.md](ARCHITECTURE.md).

Requirement IDs are stable (`FR-`, `NFR-`, etc.) so they can be referenced from tickets and tests. Priority: **M** = must (v1), **S** = should (v1 if time allows), **C** = could / later.

---

## 1. Overview

Customers search the bearings catalog, check whether a quantity is in stock (Yes/No only), and request a quote. Two channels in v1:

1. **Mobile app** (Android + iOS), invite-only.
2. **WhatsApp bot**, menu-driven, no AI, invite-only.

A **public website** (no login, catalog search only) is planned *after* v1. v1 design must not block it (see §9).

Out of scope for v1: online payment/checkout, AI/free-text chatbot, supplier login, public self-registration.

## 2. Actors

| Actor | Description | Access |
|---|---|---|
| Customer | Approved buyer | Mobile app, WhatsApp |
| Admin | Our staff | Admin web panel (see §5.6) |
| Supplier | External | Email only (no login in v1) |
| Visitor (later) | Anyone | Public website, catalog only |

## 3. Repository & Architecture

### 3.1 Monorepo layout (single repo, separate folders)

```
bearings-platform/
├── backend/     FastAPI service (API, WhatsApp webhook, email, jobs)
├── frontend/    Admin web panel now; public website later (stack TBD)
├── Bearing-Badal-App/      Customer app, Android + iOS (stack TBD)
├── docs/        Requirements, ADRs, API notes
└── README.md
```

- **R-REPO-1 (M)** One git repo, one top-level folder per deliverable; each folder independently buildable, testable and deployable.
- **R-REPO-2 (M)** No code imports across `backend/`, `frontend/`, `Bearing-Badal-App/`. The only shared contract is the API's OpenAPI schema.
- **R-REPO-3 (S)** Frontend and mobile generate typed API clients from the backend's `openapi.json` (generator depends on chosen stack).
- **R-REPO-4 (S)** Path-filtered CI so a change in one folder only runs that folder's pipeline.

### 3.2 Backend (decided)

- **NFR-B1 (M)** Python, **FastAPI**, fully **async request flow**: all route handlers `async def`; no blocking I/O (DB, HTTP, email, file) on the event loop. Any unavoidable sync/CPU work is offloaded to a threadpool or worker.
- **NFR-B2 (M)** **Async DB access**: SQLAlchemy 2.x `AsyncSession` with the **asyncpg** driver (or equivalent async driver), one session per request via FastAPI dependency, engine created at app startup and disposed at shutdown.
- **NFR-B3 (M)** **Neon Postgres** (serverless). Requirements specific to Neon:
  - Use Neon's **pooled** connection string for the app; use the **direct** string for migrations.
  - Handle PgBouncer transaction pooling: disable asyncpg prepared-statement caching (`statement_cache_size=0` / unique prepared statement names).
  - Handle cold-start / scale-to-zero: connection `pool_pre_ping`, short connect timeout, retry with backoff on first connect.
  - SSL required; DB URL only via environment variables.
  - Use Neon branches for dev/staging/preview databases.
- **NFR-B4 (M)** Migrations with **Alembic** (async-aware env); schema changes only through migrations.
- **NFR-B5 (M)** Request/response validation with Pydantic v2; settings via environment (`pydantic-settings`).
- **NFR-B6 (M)** Slow or external work (sending email, WhatsApp replies) must **not block the request**: use an outbox table + background worker (or a task queue). The quote request API returns once the request is *persisted*; email delivery is asynchronous and retried.
- **NFR-B7 (S)** Versioned API (`/api/v1`), OpenAPI docs enabled in non-prod only.
- **NFR-B8 (M)** Automated tests (pytest + async test client) including DB integration tests against a Neon branch or local Postgres.

### 3.3 Frontend & Mobile

Mobile selection: Expo/React Native with strict TypeScript; see [ADR 0001](adr/0001-mobile-expo-stack.md)
for versions and reliability/size decisions, and [MOBILE_PLAN.md](MOBILE_PLAN.md) for delivery.
Frontend selection remains pending. The table below records the original selection criteria.

Selection criteria for the pending decision (record outcome as an ADR in `docs/adr/`):

| Concern | Frontend (admin now, public site later) | Mobile |
|---|---|---|
| Must | Consume REST/OpenAPI; responsive; auth via token/cookie | Android + iOS from one team; long-lived login; secure token storage |
| Should | SSR/SEO capability for the later public site | Offline-tolerant UI (graceful errors), push notifications later |
| Candidates (not decided) | Next.js, React + Vite, Nuxt | Flutter, React Native (Expo), native |

A single stack shared between admin panel and public website is preferred; the public site needs SEO, which favours an SSR-capable framework.

## 4. Business Rules (non-negotiable)

| ID | Rule |
|---|---|
| BR-1 | Customers **never** see a stock quantity: not in any API response, error message, log exposed to clients, WhatsApp message or app screen. Only `available: true/false` for a requested quantity. |
| BR-2 | Only active customers who are admin-approved, or within their sign-up trial, can use the app or WhatsApp bot. *Changed 2026-10-25: self sign-up with a 5-day trial (FR-AUTH-9; 7 days until 2026-11-25); previously no public sign-up.* |
| BR-3 | Every quote request is emailed to **us** (the business inbox) automatically, with the customer's chosen reply channel. *Changed 2026-10-25: suppliers are no longer emailed; we contact them ourselves.* |
| BR-4 | The WhatsApp bot offers fixed choices only; unrecognised input → short help + menu, never a guess. |
| BR-5 | A customer sees only **their own** quote requests. |

**Enforcement note (BR-1):** the stock count must never leave the server for customer-facing endpoints. Use separate response schemas per audience (`BearingOptionCustomerOut` and `BearingOptionPublicOut` have no stock field; only `BearingOptionAdminOut` does — see [ARCHITECTURE.md](ARCHITECTURE.md) §4.3). Add a test that fails if any customer-facing schema contains a stock/quantity-on-hand field.

## 5. Functional Requirements

### 5.1 Authentication & Access

| ID | Requirement | Pri |
|---|---|---|
| FR-AUTH-1 | Accounts are created by an admin, or by self sign-up (FR-AUTH-9). Customers log in with their email. *Changed 2026-10-25; previously admin-only with usernames.* | M |
| FR-AUTH-2 | Admin can activate/deactivate a customer at any time; deactivation takes effect on the next request (tokens revoked/checked server-side) and blocks WhatsApp too. | M |
| FR-AUTH-3 | Mobile sessions are long-lived (user stays logged in until explicit logout) via short-lived access token + rotating refresh token, stored in OS secure storage. | M |
| FR-AUTH-4 | Admin can revoke all sessions/devices of a customer. | S |
| FR-AUTH-5 | Login throttling and lockout after repeated failures. | M |
| FR-AUTH-6 | Passwords/access codes stored hashed (argon2/bcrypt), never retrievable. | M |
| FR-AUTH-7 | Admin accounts are separate from customer accounts, with their own login; role-based access (`admin`, optionally `staff` with fewer rights). | M |
| FR-AUTH-8 | Login method per **Q1** (§10). Design the auth layer so the credential scheme can change without touching the rest of the API. | M |
| FR-AUTH-9 | **Self sign-up** (added 2026-10-25): email, phone number and password; a one-time code is emailed and the account is created once the code is verified. Each new account gets a **5-day trial** (changed 2026-11-25; previously 7) with full access; an admin approves it during or after the trial, and an unapproved account is blocked once the trial ends. The email should be a company email, but this is not checked yet (later). The phone number is contact info now and may be used for phone OTP later. | M |

### 5.2 Catalog Search & Browse

| ID | Requirement | Pri |
|---|---|---|
| FR-CAT-1 | Search by bearing number or brand. *Changed 2026-10-27: customers can no longer search by supplier; suppliers are internal and never shown to customers.* | M |
| FR-CAT-2 | Search is tolerant of formatting (case, spaces, dashes: `6205-2RS` ≈ `6205 2rs`) and supports prefix matching. | M |
| FR-CAT-3 | A bearing number has several **options** (brand / type variants). Search returns **one result per option** (one card per bearing number and brand) carrying the option id used for the availability check and the quote. Detail view lists all active options. *Changed 2026-10-27; previously results were grouped by bearing number.* | M |
| FR-CAT-4 | Filter results by **brand** (the company filter) and **city**. Each search also returns the filter choices found in its results (each list ignores its own filter). *Changed 2026-10-27; previously brand and supplier.* | M |
| FR-CAT-5 | Paginated results (cursor or offset), sensible max page size. | M |
| FR-CAT-6 | Search backed by Postgres (trigram `pg_trgm` + normalised search column); no external search engine in v1. | S |
| FR-CAT-7 | Inactive/discontinued options are hidden from customers. | M |
| FR-CAT-8 | Each option has an optional **city** (where it is offered), set by admins or the catalog import, stored with one capitalisation (`lahore` → `Lahore`). Options without a city appear only when no city filter is chosen. *Added 2026-10-27.* | M |

### 5.3 Availability Check

| ID | Requirement | Pri |
|---|---|---|
| FR-AV-1 | Customer selects an option, enters a positive integer quantity, gets `available` / `not available in that quantity`. | M |
| FR-AV-2 | Response contains no stock number, no "only X left", no remaining-quantity hints (BR-1). | M |
| FR-AV-3 | Quantity validated (integer, ≥1, upper bound). | M |
| FR-AV-4 | **Anti-probing:** repeated quantity checks could let a customer binary-search the true stock. Rate-limit availability checks per customer per option and per day, and log unusual patterns for admin review. | M |
| FR-AV-5 | Every availability check is recorded (customer, option, qty, result, channel, time) for analytics and FR-AV-4. | M |
| FR-AV-6 | If unavailable: show "Not available in this quantity, but we can order it for you". Only if the customer agrees is an **order request** created (with their consent recorded); otherwise nothing is created. *Changed 2026-10-25; previously a backorder quote was created without asking.* | M |

### 5.4 Quote Requests

| ID | Requirement | Pri |
|---|---|---|
| FR-Q-1 | Customer creates a quote request for an option + quantity in one step after availability is confirmed. | M |
| FR-Q-2 | The server **re-checks availability** at request time; client-supplied "available" is never trusted. | M |
| FR-Q-3 | Request is persisted with a human-friendly reference (e.g. `QR-000123`), customer, option, quantity, channel (`app`/`whatsapp`), timestamps. | M |
| FR-Q-4 | Idempotency: double-tap or retry must not create duplicate requests (idempotency key from client; WhatsApp message ID for the bot). | M |
| FR-Q-5 | On creation, an email goes to **us** (see §6). *Changed 2026-10-25: no supplier email.* | M |
| FR-Q-6 | Status lifecycle: `requested → quoted → closed`; optional `cancelled`. Admin can change status; every change is timestamped and attributed. | M |
| FR-Q-7 | Customer sees own request history with status; cannot see others' (BR-5). | M |
| FR-Q-8 | Optional free-text note from customer on the request (app only; WhatsApp skip in v1). | C |
| FR-Q-9 | Notify customer when status changes (in-app now; push / WhatsApp message later). | C |
| FR-Q-10 | The customer chooses how we reply: **email** (to the account email) or **WhatsApp** (to the account phone number). Stored on the request with the address at request time and shown in our email; our team replies manually. *Added 2026-10-25.* | M |

### 5.5 WhatsApp Channel

Uses the WhatsApp Business **Cloud API** (Meta) via webhook (provider can be swapped; keep it behind an interface).

| ID | Requirement | Pri |
|---|---|---|
| FR-WA-1 | Webhook endpoint verifies Meta's signature (`X-Hub-Signature-256`) and the verification handshake. Rejects unsigned/invalid calls. | M |
| FR-WA-2 | Sender identified by phone number; must match an **active customer** with a registered WhatsApp number. Unknown/disabled numbers get a fixed "no access, contact us" reply and nothing else. | M |
| FR-WA-3 | Menu: `1) Search bearings  2) My requests  3) Help`. | M |
| FR-WA-4 | Flow: search term → numbered options → pick by number → enter quantity → Yes/No → confirm → quote request. Same business logic and emails as the app (shared service layer). | M |
| FR-WA-5 | Conversation state stored in the DB (per phone number) with expiry (e.g. 15 min idle → reset to menu). State survives restarts and works across multiple server instances. | M |
| FR-WA-6 | Unrecognised input → short help + menu; never guess (BR-4). A "0"/"menu" keyword always returns to the main menu. | M |
| FR-WA-7 | Webhook returns `200` fast; processing and outbound replies are async. Duplicate deliveries (same message ID) are ignored. | M |
| FR-WA-8 | "My requests" shows the last N requests of that customer with status. | M |
| FR-WA-9 | Outbound messages respect WhatsApp rules (24-hour customer-service window; template messages needed to message outside it). | M |
| FR-WA-10 | Long result lists are paginated ("reply 9 for more"). | S |

### 5.6 Admin

Delivered as a web admin panel in `frontend/` (assumption — confirm).

| ID | Requirement | Pri |
|---|---|---|
| FR-ADM-1 | Catalog CRUD: bearings, options, brands, suppliers, **stock quantity** and **price** (only place stock and price are visible/editable). A one-row data entry form (bearing number, brand, optional supplier, city, stock, price) works like a row of the import. *Price and the form added 2026-11-25.* | M |
| FR-ADM-2 | Bulk import/update of catalog and stock from CSV/Excel with validation preview and error report. | M |
| FR-ADM-3 | Supplier records include one or more contact email addresses; an option links to at most one supplier. *Changed 2026-11-25: the supplier is optional (the stock list has none).* | M |
| FR-ADM-4 | Customer management: create, edit, activate/deactivate, reset credential, set WhatsApp number. | M |
| FR-ADM-5 | Quote requests: list, filter (status, customer, supplier, date, channel), search, view detail, change status. | M |
| FR-ADM-6 | Audit log of admin actions (who changed stock, status, access, when). | S |
| FR-ADM-7 | Resend a failed quote email. View email delivery status per request. | S |
| FR-ADM-8 | Export quote requests to CSV. | S |
| FR-ADM-9 | Access-request inbox if **Q3** chooses a "Request access" form. | C |
| FR-ADM-10 | Reporting/analytics (optional in source): top searches, searches with no results, availability checks vs. quotes, conversion to sales (needs a manual "converted" flag or sales import). | C |

## 6. Email & Notifications

| ID | Requirement | Pri |
|---|---|---|
| FR-MAIL-1 | On every quote request, send one email to the business inbox containing: reference, request type (quote request when in stock / order request with the customer's consent when not), customer name/company, email and phone, reply channel and address, bearing number, option (type/brand/supplier), quantity, channel, timestamp. *Changed 2026-10-25; previously also one to the supplier.* | M |
| FR-MAIL-2 | No email may contain stock counts or other customers' data. *Changed 2026-10-25: supplier emails are no longer sent.* | M |
| FR-MAIL-3 | Send through a transactional provider (SES, Resend, Postmark, etc. — pick one) with async client; SPF/DKIM configured on the sending domain. | M |
| FR-MAIL-4 | Delivery via outbox + worker with retry/backoff; failures visible to admin; request is never lost because email failed. | M |
| FR-MAIL-5 | ~~If a supplier has multiple addresses, all are notified (To/Cc configurable).~~ *Changed 2026-10-25: suppliers are not emailed; their addresses are kept as contact data.* | S |

## 7. Data Model (initial sketch)

`customers`, `admins`, `auth_sessions/refresh_tokens`, `brands`, `suppliers` (+ emails), `bearings` (number, normalised number), `bearing_options` (bearing, brand, type, supplier, active), `option_stock` (**stock qty**, 1:1 with option), `availability_checks`, `quote_requests` (+ `quote_status_history`), `outbox` (email + WhatsApp), `whatsapp_sessions`, `whatsapp_messages` (dedupe), `audit_log`, later `access_requests`.

Full design: [DATABASE.md](DATABASE.md). Notes: UUIDv7 primary keys; `created_at/updated_at` everywhere; stock stored only in `option_stock`, a separate table customer queries never join; indexes on normalised bearing number (trigram), brand, supplier, `quote_requests(customer_id, created_at)`.

## 8. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | **Performance:** p95 < 300 ms for search and availability check (excluding network); quote creation returns < 500 ms regardless of email provider speed. |
| NFR-2 | **Concurrency:** handle concurrent requests via async flow; DB pool sized for Neon limits; no per-request blocking calls. |
| NFR-3 | **Security:** HTTPS only; secrets in env/secret manager; rate limiting on login, availability and WhatsApp webhook (counters stored in Postgres, not process memory; no Redis in v1); CORS locked to known origins; OWASP API Top 10 review before launch. |
| NFR-4 | **Privacy:** customers isolated from each other at query level (always filter by authenticated customer ID); no stock in logs sent to third parties. |
| NFR-5 | **Reliability:** idempotent endpoints for quote creation; outbox guarantees at-least-once email; health (`/healthz`) and readiness (`/readyz`, includes DB) endpoints. |
| NFR-6 | **Observability:** structured JSON logs with request ID, error tracking (e.g. Sentry), basic metrics. |
| NFR-7 | **Data:** Neon point-in-time restore enabled; documented restore procedure; catalog import is reversible (keep previous import snapshot). |
| NFR-8 | **Scale assumption (to confirm):** hundreds of customers, tens of thousands of bearing options, low thousands of requests/day. |
| NFR-9 | **Time:** store UTC; display in the business time zone (confirm — likely Asia/Karachi). |
| NFR-10 | **Mobile:** supports current and previous major Android and iOS versions; app force-update mechanism via minimum-version check from the API. |
| NFR-11 | **Environments:** `dev`, `staging`, `prod`, each with its own Neon branch/project and WhatsApp number/sandbox. |

## 9. Future-Proofing: Public Website

- **FR-PUB-1 (C)** Unauthenticated read-only catalog search (bearing number, brand), no availability check, no quotes (assumption — confirm whether public visitors can request quotes).
- Design hooks for v1: customer-facing and public response schemas separate; API routers split by audience (`/api/v1/public`, `/api/v1/customer`, `/api/v1/admin`); caching-friendly catalog endpoints; per-IP rate limiting ready.

## 10. Open Questions / Decisions

From the source document:

| # | Question | Impact | Suggested default |
|---|---|---|---|
| Q1 | Login method: (a) username + password/code, (b) single unique code, (c) username only, customer sets own password on first login | Auth design, security | **(c)** — best balance; (b) is weakest (a leaked code = full access). Whatever is chosen, support admin reset. |
| Q2 | On insufficient stock: just "Not available", or also "Request quote anyway (longer lead time)"? | Flow, email wording, status | Offer the "quote anyway" option, flagged on the request as `backorder` — no lost sales; never reveals a number. **Resolved 2026-10-25:** offer "we can order it for you"; an order request is created only with the customer's explicit consent (FR-AV-6). |
| Q3 | How do customers get access: direct contact, or "Request access" form? | Extra endpoint + admin inbox | Direct contact for v1; add form later (FR-ADM-9). |

Raised by this review (not in source):

| # | Question |
|---|---|
| Q4 | Admin interface: web panel in `frontend/` (assumed), or something simpler first (e.g. CSV import + DB-backed admin)? |
| Q5 | Can one customer company have multiple users/phone numbers? (affects "own requests" scope) |
| Q6 | Is there one supplier per bearing option (assumed) or can an option have several suppliers? **Resolved 2026-11-25:** at most one, and it may be empty. |
| Q7 | Stock source: manually maintained, CSV upload, or sync from an existing inventory/ERP system? Freshness requirement? |
| Q8 | Do customers see prices anywhere? (Source says quotes only — assumed **no prices** in v1.) **Resolved 2026-11-25:** each option has a price for our team (admin portal and import); customers never see it. |
| Q9 | Language(s) for app and WhatsApp (English only? Urdu?). |
| Q10 | WhatsApp: existing number to migrate, or a new number? Meta Business verification status? Approved message templates needed. |
| Q11 | Quote status "Quoted": is the quote communicated outside the system (phone/email) with admin just updating status, or should admin attach a price/PDF? (Assumed outside the system.) |
| Q12 | Expected data volume and number of customers (NFR-8). |
| Q13 | Hosting target for backend (e.g. Render, Fly.io, Railway, AWS, VPS) — affects worker and region choice; ideally same region as the Neon project. |

## 11. Source-Document Notes

- Section numbering in the source skips 5.2; treated as an editorial gap, not a missing requirement.
- Analytics is marked "optional" in the source; kept as **Could** (FR-ADM-10).
- The source says the admin "keeps the app's stock list up to date" but does not say how; see FR-ADM-2 and Q7.

## 12. Suggested Delivery Phases

1. **Foundation:** repo, CI, FastAPI skeleton with async Neon connection, migrations, auth, health endpoints.
2. **Catalog & admin:** schema, import, admin catalog/customer management.
3. **Customer API:** search, availability check, quote creation, outbox + emails, history.
4. **Mobile app** (once stack decided) on the customer API.
5. **WhatsApp bot** reusing the same service layer.
6. **Hardening:** rate limits, audit log, analytics, load test, security review, launch.
7. **Later:** public website.

## 13. Acceptance Criteria (key scenarios)

1. A customer searching `6205` sees one result per brand of that bearing (changed 2026-10-27; previously grouped under the bearing); no response field anywhere contains a stock number or a supplier.
2. Checking qty 50 with 80 in stock → "Available"; qty 100 → "Not available in that quantity" (or the Q2 variant). Responses are identical in shape and do not differ in any hint of quantity.
3. Requesting a quote creates exactly one record even if the request is sent twice; the email to us is queued; the request exists even if the email provider is down, and the email is delivered after recovery.
4. A deactivated customer's next app request and next WhatsApp message are both refused.
5. Customer A cannot retrieve customer B's request by ID (returns 404).
6. WhatsApp message from an unknown number gets only the no-access reply; invalid input returns help + menu; duplicate webhook delivery does not duplicate actions.
7. Under 100 concurrent search requests, no request blocks another and p95 stays within NFR-1.
