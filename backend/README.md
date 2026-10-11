# Backend

FastAPI service for the Bearings platform: customer API, admin API, WhatsApp webhook and the
outbox worker. Design: [ARCHITECTURE.md](../docs/ARCHITECTURE.md),
[DATABASE.md](../docs/DATABASE.md), plan: [BACKEND_PLAN.md](BACKEND_PLAN.md).

## Setup

Requires Python 3.12+ and a Neon Postgres project (no local database).

```sh
py -3.12 -m venv .venv                      # Windows (macOS/Linux: python3.12 -m venv .venv)
.venv/Scripts/python -m pip install -r requirements-dev.txt   # Linux/macOS: .venv/bin/...
cp .env.example .env                        # then fill in the Neon URLs
```

`.env` needs two Neon URLs for the same database:

| Variable | Host | Used by |
|---|---|---|
| `DATABASE_URL` | `ep-…-pooler.…` (PgBouncer) | API and workers |
| `DATABASE_URL_DIRECT` | `ep-…` (no `-pooler`) | Alembic migrations only |

Use `?ssl=require` at the end of both; asyncpg rejects Neon's default `sslmode` /
`channel_binding` parameters.

## Run

Commands below assume the venv is activated (`.venv\Scripts\activate` on Windows).

```sh
alembic upgrade head                          # apply migrations (direct URL)
uvicorn app.main:create_app --factory --reload
python -m app.workers.outbox_worker           # separate process
```

- `GET /healthz`: process is up. `GET /readyz`: database answers (503 otherwise).
- API docs at `/docs` outside production.
- Production on Linux: `gunicorn -k uvicorn.workers.UvicornWorker "app.main:create_app()"`.
- Behind a reverse proxy/load balancer, start uvicorn with `--proxy-headers
  --forwarded-allow-ips=<proxy IPs>`. Login lockout is counted per client IP; without this, every
  request appears to come from the proxy.

### First admin

There is no sign-up. Create the first admin account from the command line (prompts for the
password, minimum 10 characters):

```sh
python -m app.cli create-admin --email owner@example.com --name "Owner Name"
python -m app.cli create-admin --email staff@example.com --name "Staff" --role staff
```

`admin` can manage customers, the catalog, stock, imports and settings; `staff` can view
customers and the catalog but not change them. Both can manage quote requests.

## Catalog (admin API)

Under `/api/v1/admin`: `brands`, `suppliers` (+ `…/{id}/emails`), `bearings` (search with
`?q=`; formatting-tolerant, so `6205-2RS` finds `6205 2rs`), `options`, and
`PATCH options/{id}/stock`. Nothing is deleted: send `is_active: false` instead. Stock appears
only in admin responses (BR-1).

**Import** (`/api/v1/admin/imports`): upload a `.csv` (UTF-8) or `.xlsx` file, at most 10 MB
and 100,000 rows. The upload returns a preview (counts plus every row error) and changes
nothing. Then `POST …/{id}/apply`; `POST …/{id}/revert` undoes the latest applied import.

| Column | Required | Notes |
|---|---|---|
| `bearing_number` | yes | also accepted: `bearing_no`, `number`, `bearing` |
| `brand`, `supplier` | yes | must already exist and be active (create them first) |
| `type` | | part of the option's identity: e.g. `2RS`, `ZZ`, blank |
| `supplier_part_no`, `description` | | blank keeps the current value |
| `stock` | | whole number ≥ 0 (also `qty`, `quantity`); blank keeps the current value |
| `active` | | yes/no; blank keeps the current value, new options default to yes |

A row matching an existing (bearing number, brand, supplier, type) updates that option;
otherwise the option, and if needed the bearing, is created.

> The bearing-number normalisation (`app/modules/catalog/normalize.py`) is provisional until
> it is checked against a real catalog export.

## Customer API (mobile app)

All under `/api/v1/customer`, with the customer's bearer token. Stock is never returned (BR-1).

| Endpoint | Notes |
|---|---|
| `GET bearings?q=&brand_id=&supplier_id=&offset=&limit=` | `{items, total}`; each bearing lists its active options. Offset paging, `limit` ≤ 50 |
| `GET bearings/{id}` | 404 `bearing_not_found` if hidden |
| `POST availability` `{option_id, quantity}` | `{"available": true\|false}`, same shape either way. `quantity` must be a JSON integer, 1 to 100,000 |
| `POST quotes` `{option_id, quantity, note?}` | **Requires `Idempotency-Key`** (a new UUID per tap; reuse it on retry). 201 new, 200 replay of the same key, 409 `idempotency_key_reused` if the key was used for a different option/quantity |
| `GET quotes?status=&offset=&limit=` | own quotes, newest first |
| `GET quotes/{id}` | 404 for any quote that is not the caller's |

- The server re-checks availability when a quote is created. Not available is not an error:
  the quote is created with `is_backorder: true` (longer lead time, Q2).
- **Check budget (FR-AV-4):** per customer, 10 checks per option per day and 200 per day
  overall (`AVAILABILITY_*` settings). A quote's re-check counts too. Over the budget:
  429 `availability_limit_reached`.
- Errors: `option_not_found` (404, also for inactive options), `invalid_quantity` (422).

## Quotes (admin API)

Under `/api/v1/admin/quotes`: list with `status`, `customer_id`, `supplier_id`, `channel`,
`created_from`/`created_to` and `q` (reference, bearing number or company); `GET {id}` (with
status history and email delivery status); `POST {id}/status` `{status, note?}`;
`GET {id}/emails`. Allowed: `requested → quoted → closed`, and `cancelled` from either open
state.

## Emails and the outbox worker

Each quote queues two emails in the `outbox` table in the same transaction: one to
`BUSINESS_INBOX_EMAIL`, one To/Cc the supplier's active addresses. The worker
(`python -m app.workers.outbox_worker`) sends them and retries with backoff (30 s doubling,
capped at 1 h, `OUTBOX_MAX_ATTEMPTS` tries). If there is no recipient (no inbox configured, or
a supplier without an active address) the row is stored as `failed` with the reason, visible
under `GET /api/v1/admin/quotes/{id}/emails`; the quote itself is never lost.

> Only `EMAIL_PROVIDER=fake` exists until a provider is chosen (FR-MAIL-3). It logs instead of
> sending, and the worker refuses to start with it when `ENV=prod`.

## Auth contract for client apps

- Customers are created by an admin, who receives a **one-time setup code** (shown once). The
  app calls `POST /api/v1/customer/auth/set-password` with username + setup code + new password
  and gets a session back. After that: `POST /api/v1/customer/auth/login`.
- Send `Authorization: Bearer <access_token>`. Access tokens live 15 minutes.
- On `401`, call `POST …/auth/refresh` with the refresh token. **Refresh rotates both tokens**:
  store the new pair and discard the old one. Never run two refreshes in parallel with the same
  refresh token; serialise them in the client. A replayed old refresh token signs the device out.
- Customer refresh tokens slide for 90 days (stays logged in until logout); admin 12 hours.
- Admin and customer tokens are separate: neither works on the other's endpoints.
- `GET /api/v1/customer/app-config` (no login) returns `min_mobile_version`; apps below it must
  force an update.
- Errors are always `{"code", "message"}`; branch on `code` (e.g. `invalid_credentials`,
  `too_many_attempts`, `account_disabled`, `invalid_session`).

## Checks

```sh
ruff check . && ruff format --check .
mypy app tests
lint-imports          # architecture contracts (pyproject.toml [tool.importlinter])
pytest -rs
```

Integration tests (`tests/integration`) run only when `TEST_DATABASE_URL` is set to a
**separate Neon branch**: they create and drop schema objects. They refuse to run against the
application database.

## Migrations

```sh
alembic revision --autogenerate -m "short description"   # review the file before committing
alembic upgrade head
alembic downgrade -1
```

New models must be imported in `app/models.py` so autogenerate sees them.

## Layout

```
app/
  main.py           app factory, lifespan (engine start/dispose)
  container.py      plain service factories, shared by routes and workers
  models.py         model registry for Alembic
  core/             config, logging, domain exceptions
  db/               engine (Neon/PgBouncer settings), session, declarative base
  api/              deps, error mapping, health, v1 routers by audience
  modules/          business logic per feature (no FastAPI imports allowed)
  integrations/     email and WhatsApp adapters
  workers/          background processes
tests/
  unit/  integration/  contract/   br1.py = stock-leak (BR-1) harness
```
