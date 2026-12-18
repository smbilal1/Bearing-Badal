# Bearings Platform — Architecture & Design Patterns

> Customer flow revision, 27 October 2026: five-day signup approval window, search-first home, single-brand cards, settled quantity checks, city/company result filters and Email/WhatsApp reply selection. See the [backend audit](APP_BACKEND_AUDIT.md) for current implementation gaps. Historical implementation notes below are not proof that this revision is complete. Web admin UI is deferred.

Companion to [REQUIREMENTS.md](REQUIREMENTS.md). Requirement IDs (FR-, NFR-, BR-) are referenced where relevant.

Status: v0.1 draft. Backend and DB are decided; mobile uses Expo/React Native ([ADR 0001](adr/0001-mobile-expo-stack.md)). Frontend stack remains pending.

---

## 1. Architectural Style

**Modular monolith, layered, async-first.**

- One deployable FastAPI service, organised by **feature modules** (not by technical type at the top level).
- One Postgres database (Neon). No microservices in v1: the team and data size do not justify the operational cost, and module boundaries keep a later split possible.
- Every entry point (mobile API, admin API, WhatsApp webhook, background worker) calls the **same service layer**, so business rules exist once.
- The whole request path is non-blocking: `async def` handlers, async DB driver, async HTTP/email clients (NFR-B1, B2).

## 2. System Context

```
 Mobile app ──┐                                   ┌── Neon Postgres
 Admin panel ─┼──HTTPS──▶  FastAPI backend  ◀────▶┤
 Public site ─┘   (later)  │  API + webhook       └── (pooled URL; direct URL for migrations)
                           │
 WhatsApp (Meta) ──webhook─▶│
                           │ writes outbox rows
                           ▼
                     Outbox worker ──▶ Email provider ──▶ Business inbox + Supplier
                                   └─▶ WhatsApp Cloud API (outbound replies)
```

Channels differ only in input/output formatting. Rules such as "no stock numbers", "active customers only" and "re-check availability before quoting" live in services, never in routers or WhatsApp handlers.

## 3. Layers

```
Router / Webhook handler   HTTP concerns only: parse, auth dependency, call service, map to schema
        │
Service                    Business rules, orchestration, transactions
        │
Repository                 All SQL / ORM access; returns domain objects
        │
Model (SQLAlchemy)         Tables
```

Rules:

1. Dependencies point **downward only**. A repository never calls a service; a service never imports a router.
2. Routers contain no business logic. Services contain no HTTP types (`Request`, `HTTPException`); they raise domain exceptions that each channel maps to its own output (see §4.11).
3. **Customer-facing data access always goes through a repository** whose methods take `customer_id` as a required argument (BR-5). Repositories stay thin: query helpers that enforce scoping and hide non-trivial SQL, not a wrapper around every ORM call.
4. Pydantic schemas are the API boundary; ORM models are never returned directly.
5. WhatsApp state handlers are a **presentation layer**, the same tier as routers: they parse input, call services and render text. They contain no business rules.

## 4. Design Patterns

### 4.1 Repository + Unit of Work
- One repository class per aggregate (`BearingRepository`, `QuoteRepository`, …). Customer-facing repository methods require `customer_id`, so the ownership filter cannot be forgotten.
- The **unit of work is the request or the job**: one `AsyncSession` per HTTP request, or per worker job (outbox message, inbound WhatsApp message). The service decides when to commit, so a quote and its outbox rows commit atomically.
- Neon specifics (pooled URL, `statement_cache_size=0`, `pool_pre_ping`) are confined to `db/engine.py`.

### 4.2 Dependency Injection
Services are built by **plain factory functions** in `app/container.py` (e.g. `build_quote_service(session, settings, ...)`), with no dependency on FastAPI. Both entry styles use the same factories:

- **HTTP:** `api/deps.py` wraps the factories in `Depends` providers, adding request-only concerns (current customer/admin, rate-limit guards).
- **Workers** (outbox, WhatsApp processing): open a session per job and call the factories directly. `Depends` is not available outside a request.

Tests override HTTP dependencies with fakes via `app.dependency_overrides`, and pass fakes to the factories directly for worker and service tests.

### 4.3 DTO / Schema Separation (enforces BR-1)
Separate Pydantic schemas per audience:

| Audience | Example | Stock field |
|---|---|---|
| Customer | `BearingOptionCustomerOut` | **Never** |
| Admin | `BearingOptionAdminOut` | Yes |
| Public (later) | `BearingOptionPublicOut` | Never |

A test walks all customer/public schemas and fails if any field is named like `stock`, `qty_on_hand`, `quantity_available`, etc.

### 4.4 Transactional Outbox (NFR-B6, FR-MAIL-4)
One generic `outbox` table carries all outbound work, with a `channel` column (`email`, `whatsapp`) and a channel-specific `payload` (see [DATABASE.md](DATABASE.md) §3.4).

`QuoteService.create_quote()` in **one transaction**: insert quote → insert status history → insert one `outbox` row: the email to the business inbox (changed 2026-10-25; supplier emails are no longer sent). WhatsApp replies are queued the same way (§5.3).

The worker claims rows with `FOR UPDATE SKIP LOCKED` and a **lease** (`status='sending'`, `locked_until`), sends via the matching adapter outside any DB transaction, then marks `sent` or reschedules with exponential backoff. Expired leases are reclaimed, so a worker crash mid-send cannot leave a row stuck. Admin resend resets the existing row. Result: at-least-once delivery, no lost quotes if a provider is down, safe with multiple worker instances. The API also sends new email rows itself, right after answering the request, through the same claim (`app/email_dispatch.py`); the worker's poll is then the safety net for retries and interrupted sends, and can be long (changed 2026-12-18).

### 4.5 Adapter (Ports & Adapters at the edges)
Interfaces in `integrations/`; concrete providers behind them:

- `EmailSender` → `SesEmailSender` / `ResendEmailSender` / `FakeEmailSender` (tests)
- `WhatsAppClient` → `MetaCloudClient` / `FakeWhatsAppClient`

Provider choice is config, not code change.

### 4.6 State Machine
- **WhatsApp conversation:** `MENU → AWAIT_SEARCH_TERM → AWAIT_OPTION_CHOICE → AWAIT_QUANTITY → AWAIT_CONFIRM → MENU`. State and context stored per phone number in `whatsapp_sessions` with an idle expiry. Each state is a handler class with `handle(input) -> (reply, next_state)`; unknown input yields help + menu (BR-4). Stored in DB so it survives restarts and multi-instance deploys.
- **Quote status:** `requested → quoted → closed` (+ `cancelled`). Allowed transitions defined in one place; each change writes `quote_status_history`.

### 4.7 Channel-Agnostic Service Layer
`CatalogService`, `AvailabilityService`, `QuoteService` return domain results. The mobile router serialises them to JSON; the WhatsApp handler renders them as text. No duplicated logic between channels (FR-WA-4).

**Admin services are separate.** Stock editing, catalog import, customer management and quote status changes live in admin services (e.g. `CatalogAdminService`, `QuoteAdminService`) inside the same modules. Customer-facing services never read or return stock values except as an `available` boolean; this keeps stock-aware code physically apart from customer code (BR-1).

### 4.8 Idempotency
- App: client sends an `Idempotency-Key` header; stored with a unique constraint on `(customer_id, key)`.
- WhatsApp: inbound message ID stored in `whatsapp_messages` with a unique constraint; duplicates are dropped (FR-WA-7).

### 4.9 Policy / Guard
Cross-cutting rules as small reusable pieces:
- `get_current_customer` dependency rejects inactive customers on every request (FR-AUTH-2).
- Rate-limit dependencies for login, availability checks (FR-AV-4) and webhook. Counters are stored in Postgres (§4.10).
- Ownership scoping: repositories for customer-facing reads always take `customer_id` as a required argument (BR-5), so "forgetting the filter" is not possible.

### 4.10 Shared State in Postgres
Anything that must be consistent across API instances and workers is stored in Postgres, **never in process memory**. v1 runs no Redis, to avoid operating another service.

| State | Storage |
|---|---|
| Rate-limit counters (login, availability, webhook) | Table keyed by `(scope, subject, window_start)`, incremented with `INSERT … ON CONFLICT DO UPDATE` |
| Login failures / lockout (FR-AUTH-5) | Columns or table per account |
| Idempotency keys (FR-Q-4) | Unique constraint `(customer_id, key)` |
| WhatsApp conversation state, message dedupe | `whatsapp_sessions`, `whatsapp_messages` |
| Auth sessions / refresh tokens | `auth_sessions` |
| Outbound work | Outbox table |

Expired rate-limit rows are purged periodically. If load ever outgrows this, rate limiting can move to Redis behind the same guard interface without touching services.

### 4.11 Error Mapping per Channel
Services raise domain exceptions (`NotAvailable`, `AccessDenied`, `RateLimited`, `NotFound`, …). Each channel maps them to its own output:

- **HTTP (app, admin, public):** an exception handler produces JSON `{code, message}` with the right status code.
- **WhatsApp:** the state handler renders a fixed text message and returns the conversation to a safe state, e.g. help + menu (BR-4).

No mapping ever includes stock values or internals (BR-1).

## 5. Key Flows

### 5.1 Availability check
1. Router authenticates customer, validates `{option_id, quantity}`.
2. `AvailabilityService` rate-limit check → load option's stock (repository) → compare.
3. Record an `availability_checks` row.
4. Return `{available: bool}` only.

### 5.2 Quote request
1. Router (or WhatsApp confirm step) calls `QuoteService.create_quote(customer, option_id, qty, idempotency_key, channel)`.
2. Re-check availability server-side (FR-Q-2); apply Q2 policy if unavailable.
3. In one transaction: quote + history + outbox rows. Commit.
4. Return reference (e.g. `QR-000123`). The API then sends the email in the background; the worker retries if that fails.

### 5.3 WhatsApp inbound message
1. Webhook verifies `X-Hub-Signature-256`; returns `200` immediately.
2. Message handed to async processing (background task / worker): dedupe by message ID → resolve customer by phone → reject if unknown/inactive → load session → state handler → call services → save new state and queue the reply in the outbox in one transaction; the outbox worker sends it via `WhatsAppClient` (NFR-B6).

## 6. Repository Layout

```
bearings-platform/
├── README.md
├── docs/
│   ├── REQUIREMENTS.md
│   ├── ARCHITECTURE.md
│   └── adr/                          # architecture decision records
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/                   # Alembic (async env, direct Neon URL)
│   ├── app/
│   │   ├── main.py                   # app factory, lifespan (engine start/dispose)
│   │   ├── container.py              # plain service factories (used by api/deps.py and workers)
│   │   ├── models.py                 # model registry for Alembic autogenerate
│   │   ├── cli.py                    # operator commands (create-admin)
│   │   ├── core/                     # config, logging, clock, unit-of-work protocol, domain exceptions
│   │   ├── db/                       # engine.py, session.py, base.py
│   │   ├── api/
│   │   │   ├── deps.py               # Depends wrappers around container.py + auth/rate-limit guards
│   │   │   ├── errors.py             # domain exception → HTTP JSON mapping
│   │   │   ├── middleware.py         # request ID, last-resort 500 handling
│   │   │   ├── health.py             # /healthz, /readyz
│   │   │   └── v1/
│   │   │       ├── customer/         # auth, catalog, availability, quotes routers
│   │   │       ├── admin/            # catalog, customers, quotes, import routers
│   │   │       ├── public/           # reserved: future website
│   │   │       └── webhooks/         # whatsapp.py
│   │   ├── modules/                  # business logic, one folder per feature
│   │   │   ├── auth/                 #   models.py schemas.py repository.py service.py admin_service.py
│   │   │   ├── customers/
│   │   │   ├── catalog/
│   │   │   ├── availability/
│   │   │   ├── quotes/
│   │   │   ├── suppliers/
│   │   │   ├── notifications/        #   outbox model + service
│   │   │   ├── rate_limit/           #   Postgres-backed fixed-window counters (§4.10)
│   │   │   ├── app_config/           #   runtime settings, e.g. min_mobile_version
│   │   │   └── whatsapp/             #   states/ (presentation), session store, message renderer, error → text mapping
│   │   ├── integrations/
│   │   │   ├── email/                #   base.py, ses.py/resend.py, fake.py
│   │   │   └── whatsapp/             #   base.py, meta_cloud.py, fake.py
│   │   └── workers/
│   │       └── outbox_worker.py
│   └── tests/
│       ├── unit/
│       ├── integration/              # real Postgres (Neon branch or local)
│       └── contract/                 # e.g. "no stock field in customer schemas"
├── frontend/                         # stack TBD: admin panel, later public site
└── Bearing-Badal-App/                           # stack TBD: Android + iOS customer app
```

**Boundary rule:** `modules/` knows nothing about HTTP, WhatsApp payloads or email providers. `api/` and `integrations/` are thin edges around it.

## 7. Conventions

| Topic | Convention |
|---|---|
| IDs | UUID (v7/ULID if available) PKs; human-friendly `QR-######` reference for quotes |
| Time | UTC in DB (`timestamptz`); convert at presentation |
| Errors | Domain exceptions (`NotAvailable`, `AccessDenied`, …) mapped per channel (§4.11): JSON `{code, message}` for HTTP, fixed text for WhatsApp; never leak stock or internals |
| Naming | `snake_case` Python, `/api/v1/...` plural REST resources |
| Config | Environment variables via `pydantic-settings`; no secrets in repo |
| Migrations | Alembic only; no manual schema edits; reversible where feasible |
| Logging | Structured JSON with request ID; no stock values or secrets |
| Shared state | Postgres only in v1 (§4.10); nothing that must be consistent across instances lives in process memory |
| Testing | Services tested with fake repos/adapters; repositories against real Postgres; one contract test enforcing BR-1 |
| Async | No blocking calls in handlers; CPU-heavy work (e.g. big CSV import) goes to a worker/threadpool |

## 8. Deployment Topology (v1)

- **API process:** `uvicorn`/`gunicorn` with async workers.
- **Worker process:** same codebase, different entry point (`workers/outbox_worker.py`); runs the outbox loop.
- **DB:** Neon (pooled URL for app + worker, direct URL for migrations). Branches for dev/staging.
- Migrations run as a release step, before new app version starts.
- No Redis in v1: rate limits, lockouts, idempotency and sessions are in Postgres (§4.10).
- If the project grows: the outbox worker can move to a proper queue (Redis/SQS), and rate limiting to Redis, without touching services.

## 9. Evolution Path

| Need | Change |
|---|---|
| Public website | Add routers under `api/v1/public/` with `*PublicOut` schemas; add caching and IP rate limiting. No service changes. |
| Search quality / scale | Move from `pg_trgm` to a dedicated search engine behind `CatalogRepository`. |
| Push / WhatsApp status notifications | Add notification types to the outbox; new adapters. |
| Multi-user customer companies | Introduce `organizations`; ownership scoping changes from `customer_id` to `org_id` inside repositories only. |
| Splitting services | Modules already isolate data and logic; extract `whatsapp` or `notifications` first. |

## 10. Open Architectural Decisions

1. Background execution for WhatsApp processing: FastAPI `BackgroundTasks` (simple, in-process) vs. the DB-backed worker (more reliable). **Recommended:** persist inbound message first, process in worker.
2. ~~Auth token format~~ **Decided (B2):** opaque access tokens (15 min) + rotating refresh tokens, both stored as HMAC hashes in `auth_sessions` and checked on every request. See DATABASE.md §3.1.
3. Mobile: **selected Expo/React Native** ([ADR 0001](adr/0001-mobile-expo-stack.md), [delivery plan](MOBILE_PLAN.md)). Frontend stack remains pending.
4. Hosting target and region (co-locate with the Neon region).
