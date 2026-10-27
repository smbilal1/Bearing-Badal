# Bearings Platform — Backend Delivery Plan

Companion to [REQUIREMENTS.md](REQUIREMENTS.md), [ARCHITECTURE.md](ARCHITECTURE.md) and [DATABASE.md](DATABASE.md).
Status: v0.1 draft. Scope: `backend/` only.
Progress: **B1 done, B2 done, B3 built, B4 built, self sign-up built, new request flow built** (requirement changes 2026-10-25: FR-AUTH-9, migration 0006; reply channel, order consent, no supplier email, brand list: FR-Q-10, FR-AV-6, migration 0007; 2026-10-27: one search result per bearing + brand, brand and city filters with choices, suppliers hidden from customers: FR-CAT-1/3/4/8, migration 0008) (integration tests for B2–B4 pending a Neon test branch; B3's "done when" also needs a real catalog file to settle the bearing-number normaliser; B4 sends email through the fake provider until FR-MAIL-3's provider is chosen; see backend/README.md).

Each phase ships something that runs and is tested on its own. **Every Must (M) requirement is built in the phase that introduces the feature it protects**: rate limits with their endpoints, admin quote management with quotes. Hardening holds only Should/Could items and launch checks.

---

## 1. Phase Overview

| Backend phase | Delivers | REQUIREMENTS §12 phase | DATABASE §9 migration step |
|---|---|---|---|
| **B1 Foundation** | Runnable skeleton, Neon connection, CI, guardrails | 1 Foundation | 1 |
| **B2 Identity & Access** | Admin + customer auth, sessions, lockout, customer management | 1 Foundation (auth), 2 (customer mgmt) | 2 |
| **B3 Catalog & Admin Catalog** | Catalog schema, admin CRUD, stock, CSV/Excel import, search | 2 Catalog & admin | 3, 7 |
| **B4 Customer API & Quotes** | Search, availability, quotes, outbox worker + emails, history, admin quote management | 3 Customer API | 4 |
| **B5 WhatsApp Bot** | Webhook, inbound worker, state machine, replies via outbox | 5 WhatsApp bot | 5 |
| **B6 Hardening & Launch** | Audit log, resend/export, load test, security review, launch | 6 Hardening | 6 |
| *Later* | Public website endpoints | 7 Later | — |

§12 phase 4 (mobile app) has no backend phase of its own. The mobile app is built against the customer API from **B4** onwards, using the OpenAPI schema (R-REPO-3). The minimum-version endpoint for NFR-10 ships in B2.

```
B1 ──▶ B2 ──▶ B3 ──▶ B4 ──▶ B5 ──▶ B6
                       │
                       └──▶ mobile app work can start (customer API stable)
```

## 2. Decisions Needed Before Each Phase

Work is not blocked: each item has a default that the plan assumes until you decide otherwise.

| Decision | Blocks | Default assumed |
|---|---|---|
| Python version / tooling | B1 | **Decided:** Python 3.12, `requirements.txt` + `requirements-dev.txt` (pip/venv), `ruff`, `mypy`, `pytest`; `pyproject.toml` holds tool config only. UUIDv7 via `uuid-utils` |
| Q13 hosting target + region | B1 (deploy config), B6 | Container-based host in the same region as the Neon project; decide before B6 |
| Local dev database | B1 | **Decided:** no Docker. Neon (Postgres 18) for dev; a separate Neon branch as `TEST_DATABASE_URL` for integration tests |
| Q1 login method | B2 | **Implemented:** (c) hardened with a one-time setup code issued by the admin (DATABASE.md §3.1) |
| Token format (ARCH §10 #2) | B2 | **Decided:** opaque access tokens + rotating refresh tokens, all DB-backed |
| Q6 one supplier per option | B3 | Yes, one supplier |
| Q7 stock source | B3 | Manual edits + CSV/Excel upload; no ERP sync |
| Catalog sample data | B3 | **Needed:** a real export to fix the bearing-number normalisation rule (DATABASE §3.2) |
| Q2 quote when unavailable | B4 | **Changed 2026-10-25:** "we can order it for you"; an order request (`is_backorder = true`) only with the customer's consent |
| Email provider (FR-MAIL-3) | B4 | Behind the `EmailSender` interface; `FakeEmailSender` until chosen. SPF/DKIM before B6 |
| Business time zone (NFR-9) | B4 (emails) | Asia/Karachi |
| Q10 WhatsApp number + Meta verification | B5 | **Start during B1/B2:** Meta Business verification and template approval take days to weeks and are outside our control |
| Q9 languages | B5 | English only |

## 3. Phases

### B1 — Foundation

**Goal:** an empty but production-shaped service: it starts, connects to Neon, runs migrations, passes CI, and already enforces the architectural guardrails.

**Build**
- `backend/` project: `requirements*.txt`, `pyproject.toml` (tool config), `ruff`, `mypy`, `pytest` + `pytest-asyncio` + `httpx.AsyncClient`.
- `core/config.py` (`pydantic-settings`: pooled + direct DB URLs, env name, CORS origins); `core/logging.py` (structured JSON logs, request-ID middleware); `core/exceptions.py` (base domain exceptions).
- `db/engine.py` with the Neon settings: pooled URL, `statement_cache_size=0`, `pool_pre_ping`, short connect timeout, retry with backoff on first connect, SSL required. `db/session.py` (session per request / per job), `db/base.py` (UUIDv7 PK mixin, timestamp mixin).
- `main.py`: app factory, lifespan (engine start/dispose), `/api/v1` router mount; OpenAPI docs only outside prod (NFR-B7).
- `container.py` (plain service factories) and `api/deps.py` (Depends wrappers), both empty but in place. `api/errors.py`: domain exception → JSON `{code, message}`.
- `/healthz` (process) and `/readyz` (includes a DB round-trip) (NFR-5).
- Alembic with an async env using the **direct** URL. Migration step 1: extensions `pg_trgm`, `citext`; `app_settings`; `quote_reference_seq`.
- `workers/` entry-point skeleton (a no-op loop with graceful shutdown).
- **Guardrails, in place from day one:**
  - `import-linter` contracts: `modules/` must not import `api/` or `integrations/` concrete providers or FastAPI; layering downward only.
  - BR-1 test harness: fixtures seed a **sentinel stock value** (e.g. `987654`), plus a helper that asserts it never appears in a response, rendered message or email. Later phases add their cases to it.
- CI (path-filtered to `backend/**`, R-REPO-4): lint, type check, import-linter, unit tests, integration tests against Postgres, `alembic upgrade head` then `downgrade` check.
- `.env.example`; `backend/README.md` (run, test, migrate).

**Requirements:** NFR-B1–B5, NFR-B7, NFR-B8, NFR-5 (health), NFR-6 (logs), R-REPO-1, R-REPO-4.
**Tests:** app starts; `/readyz` fails cleanly when the DB is down; migration up/down; the import-linter contract runs.
**Done when:** `pytest` and CI are green; `/readyz` returns OK against a Neon dev branch; a new developer can follow the README and start the service.

### B2 — Identity & Access

**Goal:** admins and customers can log in; admins manage customers; deactivation works immediately.

**Build**
- Migration step 2: `admins`, `customers`, `customer_phones`, `auth_sessions`, `rate_limit_counters`.
- `modules/auth`: password hashing (argon2), opaque access + rotating refresh tokens stored hashed, `family_id` reuse detection, logout, first-login "set password" flow (Q1 c). Credential logic isolated so Q1 can change (FR-AUTH-8).
- **Rate-limit primitive** (Postgres-backed, `INSERT … ON CONFLICT … RETURNING count`) as a reusable guard, plus login throttling and lockout (FR-AUTH-5). Purge job for expired windows.
- Guards: `get_current_customer` (rejects inactive customers on every request), `get_current_admin` with role check (`admin` / `staff`).
- `modules/customers`: admin service for create, edit, activate/deactivate, credential reset, WhatsApp numbers (partial-unique phone), revoke all sessions.
- Admin bootstrap: a CLI command to create the first admin (admins cannot sign up).
- *Added 2026-10-25 (FR-AUTH-9):* customer self sign-up with an emailed code, 7-day trial, admin approval; login by email (usernames dropped). Migration 0006. The WhatsApp bot (B5) must apply the same access rule (`app/modules/customers/access.py`) when it resolves a customer by phone.
- `GET /api/v1/customer/app-config` returning `min_mobile_version` from `app_settings` (NFR-10).

**Endpoints:** `POST /customer/auth/{login,refresh,logout,set-password}`, `GET /customer/me`; `POST /admin/auth/{login,refresh,logout}`; `/admin/customers` CRUD + `POST …/{id}/activate|deactivate|reset-credential|revoke-sessions`, `…/{id}/phones`.
**Requirements:** BR-2, FR-AUTH-1–8, FR-ADM-4, NFR-3 (login rate limiting), NFR-10.
**Tests:** token rotation and reuse detection; lockout after N failures; staff vs admin permissions; deactivated customer refused on the next request.
**Done when:** acceptance §13 #4 (app half) passes: a deactivated customer's next app request is refused.

### B3 — Catalog & Admin Catalog

**Goal:** admins maintain the catalog and stock; the search engine exists and is fast.

**Build**
- Migration step 3: `brands`, `suppliers`, `supplier_emails`, `bearings`, `bearing_options`, `option_stock`, `catalog_imports`. Then step 7: search indexes (`text_pattern_ops`, trigram GIN on `number_normalized` and `(name::text)`).
- Bearing-number normaliser (one function, shared by writes, imports and search queries), settled against the real catalog sample.
- `modules/catalog`: `CatalogAdminService` for CRUD of brands, suppliers (+ emails), bearings, options; stock edits in `option_stock` only, created in the same transaction as the option. `CatalogRepository` search query (prefix → trigram fallback, filter by brand/supplier, active only, paginated) — **never joins `option_stock`**.
- `import-linter` contract: only availability, quote and admin services may import `OptionStock`.
- Import (FR-ADM-2): upload CSV/Excel → validate → **preview** with a per-row error report → apply in one transaction, storing the previous values in `catalog_imports.snapshot` → revert. Parsing runs off the event loop (threadpool/worker).
- Admin schemas `*AdminOut` include stock; customer schemas are defined now (`BearingOptionCustomerOut`) and added to the BR-1 harness.

**Endpoints:** `/admin/brands`, `/admin/suppliers` (+ emails), `/admin/bearings`, `/admin/options` (+ `PATCH …/{id}/stock`), `/admin/imports` (upload, preview, apply, revert).
**Requirements:** FR-ADM-1, FR-ADM-2, FR-ADM-3, FR-CAT-2, FR-CAT-6, NFR-7 (reversible import).
**Tests:** normaliser cases (`6205-2RS` ≈ `6205 2rs`); import preview/apply/revert; search query plans use the indexes on a seeded catalog of ~50k options.
**Done when:** a real catalog file imports cleanly and can be reverted; admin search returns results within NFR-1 on seeded data.

### B4 — Customer API & Quotes

**Goal:** the complete customer journey over the app API, including emails and admin quote management. After this phase the mobile app can be built.

**Build**
- Migration step 4: `availability_checks`, `quote_requests`, `quote_status_history`, `outbox`.
- `CatalogService` (customer): search, bearing detail with active options grouped (FR-CAT-1–5, 7).
- `AvailabilityService`: validate qty (int, ≥1, upper bound); **anti-probing rate limits** per customer per option per day (FR-AV-4); record every check; return `{available}` only. Missing stock row = not available.
- `QuoteService.create_quote`: idempotency key (`Idempotency-Key` header), server-side re-check recorded as `source = 'quote'` and counted in the same limits, Q2 backorder flag, snapshot columns + `supplier_id`, reference format guarded against `lpad` truncation, status history, two outbox rows, all in **one transaction**.
- Quote status state machine (allowed transitions in one place), `QuoteAdminService` for list/filter/search/detail/status change (FR-ADM-5, FR-Q-6).
- `modules/notifications` + `workers/outbox_worker.py`: lease-based claim (`SKIP LOCKED` + `locked_until`), send outside the transaction, backoff, `failed` after max attempts. `integrations/email`: `EmailSender` interface, `FakeEmailSender`, and the chosen provider. Email templates (internal + supplier) with no stock and no other customers' data (FR-MAIL-2).
- Customer quote history scoped by `customer_id` in the repository (BR-5).

**Endpoints:** `GET /customer/bearings?q=&brand_id=&supplier_id=&offset=&limit=` (offset paging: results are ranked by similarity, which keyset cursors do not fit; FR-CAT-5 allows either), `GET /customer/bearings/{id}`, `POST /customer/availability`, `POST /customer/quotes`, `GET /customer/quotes`, `GET /customer/quotes/{id}`; `/admin/quotes` (list/filter/detail), `POST /admin/quotes/{id}/status`, `GET /admin/quotes/{id}/emails` (delivery status, FR-ADM-7 view).
**Requirements:** BR-1, BR-3, BR-5, FR-CAT-1–5, FR-CAT-7, FR-AV-1–6, FR-Q-1–7, FR-ADM-5, FR-MAIL-1–5, NFR-B6, NFR-1, NFR-4.
**Tests:** the BR-1 sentinel never appears in any customer response or email; availability responses identical in shape for yes/no; rate limit reached through `/availability` and through `/quotes`; idempotent double submit; provider down → quote persisted, emails sent after recovery; worker crash mid-send → row reclaimed.
**Done when:** acceptance §13 #1, #2, #3 and #5 pass. OpenAPI for the customer API is frozen as v1 for the mobile team.

### B5 — WhatsApp Bot

**Goal:** the same journey over WhatsApp, reusing B4 services unchanged.

**Build**
- Migration step 5: `whatsapp_messages` (inbound), `whatsapp_sessions`.
- `api/v1/webhooks/whatsapp.py`: verification handshake, `X-Hub-Signature-256` check, persist inbound message (unique `wa_message_id`), return `200` immediately. Webhook rate limit.
- Inbound worker (ARCH §10 #1, recommended option): claim message → resolve active customer by active phone → unknown/inactive gets the fixed no-access reply only → load session (15-minute idle expiry) → state handler → services → save state + queue reply in `outbox` in one transaction.
- *Added 2026-10-27:* the bot uses the same customer search (`CatalogService.search`: one result per option, no suppliers), so its option list matches the app's cards.
- *Added 2026-10-25:* requests from the bot need a `reply_via` (most likely `whatsapp`). `QuoteService` currently takes `reply_to` from `customers.phone_e164`; for the bot it should be the number that sent the message (it may be a `customer_phones` number), so pass it in.
- `modules/whatsapp/states/`: `MENU`, `AWAIT_SEARCH_TERM`, `AWAIT_OPTION_CHOICE`, `AWAIT_QUANTITY`, `AWAIT_CONFIRM`; `0`/`menu` always returns to the menu; unknown input → help + menu; "My requests" (last N); "reply 9 for more" pagination (FR-WA-10). Domain exceptions mapped to fixed text (ARCH §4.11).
- `integrations/whatsapp`: `WhatsAppClient` interface, `MetaCloudClient`, `FakeWhatsAppClient`; outbox worker handles `channel = 'whatsapp'`. 24-hour window tracking (last inbound time) and template messages outside it (FR-WA-9).

**Requirements:** BR-2, BR-4, FR-WA-1–10, FR-Q-4 (message ID as idempotency key).
**Tests:** a scripted conversation end to end with the fake client; invalid signature rejected; duplicate delivery → one action; deactivated number refused; session survives a restart; the BR-1 sentinel never appears in a rendered reply.
**Done when:** acceptance §13 #4 (WhatsApp half) and #6 pass, and a real conversation works on the Meta test number.

### B6 — Hardening & Launch

**Goal:** production readiness. Only Should/Could items and launch checks; no Must feature is left for this phase.

**Build**
- Migration step 6: `audit_log`; record stock, status, access and import actions (FR-ADM-6).
- Resend a failed email from admin (FR-ADM-7), CSV export of quotes (FR-ADM-8).
- Probing-pattern report for admins (FR-AV-4 review side); retention jobs (DATABASE §8).
- Error tracking (Sentry) and basic metrics (NFR-6); CORS locked to known origins; secrets in the host's secret manager.
- Load test: 100 concurrent searches (acceptance §13 #7), availability and quote creation against NFR-1 targets on a staging Neon branch. Decide scale-to-zero for prod.
- OWASP API Top 10 review (NFR-3); Neon point-in-time restore enabled and the restore procedure documented and rehearsed (NFR-7).
- Deployment: API + worker processes, migrations as a release step, `dev`/`staging`/`prod` environments (NFR-11).
- Optional if time allows: FR-Q-8 customer note, FR-ADM-10 analytics.

**Requirements:** FR-ADM-6–8, NFR-3, NFR-6, NFR-7, NFR-11, NFR-1/2 verification.
**Done when:** all of acceptance §13 passes on staging; the security review has no open high-severity findings; a production deploy and a rollback have been rehearsed.

### Later — Public Website

Routers under `api/v1/public/` with `*PublicOut` schemas, caching headers and per-IP rate limits; no service changes (ARCH §9, FR-PUB-1).

## 4. Acceptance Criteria by Phase

| REQUIREMENTS §13 | Phase |
|---|---|
| #1 search shows grouped options, no stock anywhere | B4 (schemas from B3) |
| #2 availability yes/no, identical shape | B4 |
| #3 one quote on double submit; emails survive provider outage | B4 |
| #4 deactivated customer refused (app / WhatsApp) | B2 / B5 |
| #5 customer A cannot read customer B's quote (404) | B4 |
| #6 WhatsApp unknown number, invalid input, duplicate delivery | B5 |
| #7 100 concurrent searches within p95 | B6 |

## 5. Working Rules for Every Phase

- Each phase ends with green CI, its migrations reversible, and its acceptance items passing.
- New customer-facing schemas, messages and emails are added to the BR-1 sentinel harness in the same pull request.
- Services are tested with fake repositories/adapters; repositories against real Postgres.
- The docs are updated in the same pull request when a decision changes them.
