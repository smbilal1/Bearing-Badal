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

Admins cannot sign up. Create the first admin account from the command line (prompts for the
password, minimum 10 characters):

```sh
python -m app.cli create-admin --email owner@example.com --name "Owner Name"
python -m app.cli create-admin --email staff@example.com --name "Staff" --role staff
```

`admin` can manage customers, the catalog, stock, imports and settings; `staff` can view
customers and the catalog but not change them. Both can manage quote requests. Only `admin`
can approve signed-up customers.

**Testing without email (temporary).** Until an email account is set up:

- `SIGNUP_TEST_CODE=000000` in `.env` makes every sign-up code `000000`. Refused when
  `ENV=prod`. Remove it once email sending works.
- `python -m app.cli seed-demo` inserts a demo catalog for testing: 12 bearing numbers,
  5 brands and 4 cities, under the supplier "Demo Supplier", with stock. Some options have no
  stock, to try the "we can order it for you" path. It can be run again safely; stock is reset.

## Catalog (admin API)

Under `/api/v1/admin`: `brands`, `suppliers` (+ `…/{id}/emails`), `bearings` (search with
`?q=`; formatting-tolerant, so `6205-2RS` finds `6205 2rs`), `options`, and
`PATCH options/{id}/stock` (`{stock?, price?}`; only the fields sent change, `price: null`
clears it). Nothing is deleted: send `is_active: false` instead. Stock and price appear only
in admin responses (BR-1): customers get quotes, never prices.

An option's supplier is optional (changed 2026-11-25: the stock list has none). Options without
a supplier are offered to customers like any other.

**Data entry** (`POST /api/v1/admin/catalog-entries`): one stock-list row typed in by hand,
`{bearing_number, brand, supplier_id?, type?, city?, description?, stock?, price?}`. Same rules
as the import: `6014-2Z NKE` with brand NKE is bearing `6014-2Z`; a new bearing or brand is
created; an existing option with the same bearing, brand, supplier and type is updated (blank
fields keep their values). 201 created, 200 updated.

**Import** (`/api/v1/admin/imports`): upload a `.csv` (UTF-8) or `.xlsx` file, at most 10 MB
and 100,000 rows. The upload returns a preview (counts plus every row error) and changes
nothing. Then `POST …/{id}/apply`; `POST …/{id}/revert` undoes the latest applied import,
including the brands it created. The stock list (`Item, Brand, Quantity, Price`) imports as is.

| Column | Required | Notes |
|---|---|---|
| `bearing_number` | yes | also accepted: `item`, `bearing_no`, `number`, `bearing`. A trailing brand word is removed: `6014-2Z NKE` (brand NKE) is `6014-2Z` |
| `brand` | yes | created if it does not exist; an inactive brand is an error |
| `supplier` | | optional; when given it must already exist and be active |
| `type` | | part of the option's identity: e.g. `2RS`, `ZZ`, blank |
| `supplier_part_no`, `description` | | blank keeps the current value |
| `city` (or `location`) | | e.g. `Lahore`; blank keeps the current value |
| `stock` | | whole number ≥ 0 (also `qty`, `quantity`); blank keeps the current value |
| `price` | | number ≥ 0, rounded to 2 decimals (also `unit_price`, `rate`); admin-only; blank keeps the current value |
| `active` | | yes/no; blank keeps the current value, new options default to yes |

A row matching an existing (bearing number, brand, supplier, type) updates that option (no
supplier counts as a value of its own); otherwise the option, and if needed the bearing, is
created.

Customers can search `6014-2Z NKE` or `NKE 6014-2Z`: when the first or last word is an active
brand name, the rest is searched as a bearing number within that brand.

> The bearing-number normalisation (`app/modules/catalog/normalize.py`) was checked against the
> stock list of 2026-11-12 (134 items, SKF and NKE): no two items collapse to the same number.

## Customer API (mobile app)

All under `/api/v1/customer`, with the customer's bearer token. Stock is never returned (BR-1).

| Endpoint | Notes |
|---|---|
| `GET brands` | all brands that have bearings to offer, `[{id, name}]`. The choices for the current search come in `filters` of `GET bearings` |
| `GET bearings?q=&brand_id=&city=&offset=&limit=` | **one item per bearing + brand** (one card each) plus the filter choices for this search; see the example below. `q` matches the bearing number or brand. Offset paging, `limit` ≤ 50 |
| `GET bearings/{id}` | the bearing with all its active options; 404 `bearing_not_found` if hidden |
| `POST availability` `{option_id, quantity}` | `{"available": true\|false}`, same shape either way. `quantity` must be a JSON integer, 1 to 100,000 |
| `POST quotes` `{option_id, quantity, reply_via, order_consent?, note?}` | `reply_via`: `email` or `whatsapp`. **Requires `Idempotency-Key`** (a new UUID per tap; reuse it on retry). 201 new, 200 replay of the same key, 409 `idempotency_key_reused` if the key was used for a different option/quantity/reply_via |
| `GET quotes?status=&offset=&limit=` | own quotes, newest first |
| `GET quotes/{id}` | 404 for any quote that is not the caller's |

Search response (changed 2026-10-27). Show one card per item. Use the item's `option_id` for
`POST availability` and `POST quotes`. `filters` fills the brand and city filter choices; each
list ignores its own filter, so after choosing a brand the other brands are still offered.
Suppliers are never shown to customers.

```json
{
  "items": [
    {
      "option_id": "0192f0c4-...",
      "bearing_id": "0192f0c3-...",
      "bearing_number": "6205-2RS",
      "description": "Deep groove ball bearing",
      "brand": {"id": "0192f0a1-...", "name": "SKF"},
      "type": "2RS",
      "city": "Lahore"
    }
  ],
  "total": 1,
  "filters": {
    "brands": [{"id": "0192f0a1-...", "name": "SKF"}, {"id": "0192f0a2-...", "name": "FAG"}],
    "cities": ["Karachi", "Lahore"]
  }
}
```

- **The flow:** search (optionally filtered by brand) → `POST availability` → if available,
  `POST quotes` with the customer's reply choice. If not available, the app shows "not
  available, but we can order it for you"; if the customer agrees, `POST quotes` with
  `order_consent: true` creates an **order request** (`is_backorder: true`).
- The server re-checks availability when a quote is created. Not available without
  `order_consent: true`: 409 `order_consent_required` (nothing is created; the same
  Idempotency-Key can be sent again with consent). This can happen even after
  `POST availability` said `true`, if stock changed in between: the app should then show the
  same "we can order it for you" prompt.
- `reply_via: whatsapp` replies go to the account's phone number; an account without one
  gets 422 `phone_required`. `reply_to` in the response shows where we will reply.
- Only the business inbox is emailed (`BUSINESS_INBOX_EMAIL`); suppliers are not. Our team
  replies to the customer manually by the chosen channel, then marks the request `quoted`.
- **Check budget (FR-AV-4):** per customer, 10 checks per option per day and 200 per day
  overall (`AVAILABILITY_*` settings). A quote's re-check counts too. Over the budget:
  429 `availability_limit_reached`.
- Errors: `option_not_found` (404, also for inactive options), `invalid_quantity` (422).

## Quotes (admin API)

Under `/api/v1/admin/quotes`: list with `status`, `customer_id`, `supplier_id`, `channel`,
`reply_via`, `is_backorder` (true: order requests), `created_from`/`created_to` and `q`
(reference, bearing number, company or email); `GET {id}` (with
status history and email delivery status); `POST {id}/status` `{status, note?}`;
`GET {id}/emails`. Allowed: `requested → quoted → closed`, and `cancelled` from either open
state.

## Emails and the outbox worker

Each quote queues one email to `BUSINESS_INBOX_EMAIL` in the `outbox` table in the same
transaction (suppliers are not emailed since 2026-10-25). It says whether it is a quote request
(in stock) or an order request (not in stock, customer agreed), and how and where to reply. The
worker (`python -m app.workers.outbox_worker`) sends it and retries with backoff (30 s
doubling, capped at 1 h, `OUTBOX_MAX_ATTEMPTS` tries). If no inbox is configured the row is
stored as `failed` with the reason, visible under `GET /api/v1/admin/quotes/{id}/emails`; the
quote itself is never lost.

**Sent immediately, worker as safety net.** With `EMAIL_SEND_IMMEDIATELY=true` (the default) the
API sends new emails (quote alerts, sign-up codes) itself, in a background task right after the
request is answered (`app/email_dispatch.py`). It claims rows with the same lease and `SKIP
LOCKED` as the worker, so an email is never sent by both. A send that fails, or that a restart
cut short, stays in the outbox and the worker sends it at its next poll. The worker therefore
only needs a long `OUTBOX_POLL_INTERVAL_SECONDS` (e.g. `600`), which also lets Neon scale to
zero when the app is idle. Keep the worker running: it does the retries and housekeeping. With
`EMAIL_SEND_IMMEDIATELY=false` only the worker sends, so use a short poll (e.g. `2`).

> `EMAIL_PROVIDER=smtp` sends through a mailbox: set `EMAIL_FROM` to the mailbox address and
> `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURITY` (`ssl` for 465, `starttls` for 587), `SMTP_USERNAME`,
> `SMTP_PASSWORD`. `EMAIL_PROVIDER=fake` logs instead of sending; the worker and the API refuse
> to start with it when `ENV=prod`.

## Auth contract for client apps

- Customers log in with **email + password**: `POST /api/v1/customer/auth/login`.
- **Self sign-up** (FR-AUTH-9):
  1. `POST /api/v1/customer/auth/signup` `{email, phone, password}` returns `202` and emails a
     6-digit code (valid 10 minutes). Same answer for an email that already has an account (it
     gets no code), so the endpoint does not reveal who is registered.
  2. `POST /api/v1/customer/auth/verify-email` `{email, code, password}` (the same password)
     creates the account, starts the **5-day trial** and returns tokens. Wrong or expired code:
     401 `invalid_code`; after 5 wrong tries the code stops working.
  3. `POST /api/v1/customer/auth/resend-code` `{email}`: a new code, at most once a minute.
  - Phone numbers must be in international format (`+923001234567`).
  - `GET /api/v1/customer/me` returns `access_status` (`trial` / `approved`) and `trial_ends_at`.
  - After the trial, an unapproved account gets 403 `trial_expired` on login, and its sessions
    stop working (401 on the next request, refresh refused).
  - Admins approve with `POST /api/v1/admin/customers/{id}/approve`; find accounts waiting
    with `GET /api/v1/admin/customers?status=trial_expired` (or `status=trial`).
  - Locally (fake email provider) the code appears in the **API's log** as the email subject
    `Your verification code: 123456` (or the worker's, with `EMAIL_SEND_IMMEDIATELY=false`).
- Customers created by an admin are approved at once and get a **one-time setup code** (shown
  once to the admin). The app calls `POST /api/v1/customer/auth/set-password` with email +
  setup code + new password and gets a session back.
- Send `Authorization: Bearer <access_token>`. Access tokens live 15 minutes.
- On `401`, call `POST …/auth/refresh` with the refresh token. **Refresh rotates both tokens**:
  store the new pair and discard the old one. Never run two refreshes in parallel with the same
  refresh token; serialise them in the client. A replayed old refresh token signs the device out.
- Customer refresh tokens slide for 90 days (stays logged in until logout); admin 12 hours.
- Admin and customer tokens are separate: neither works on the other's endpoints.
- `GET /api/v1/customer/app-config` (no login) returns `min_mobile_version`; apps below it must
  force an update.
- Errors are always `{"code", "message"}`; branch on `code` (e.g. `invalid_credentials`,
  `too_many_attempts`, `account_disabled`, `trial_expired`, `invalid_code`, `invalid_session`).

### Admin password reset and change

- `POST /api/v1/admin/auth/forgot-password` `{email}` returns `202` with the same message
  whether or not the email belongs to an active admin. A real admin gets an email with a link
  to `{ADMIN_PORTAL_URL}/reset-password?token=…`, valid `ADMIN_PASSWORD_RESET_TTL_MINUTES`
  (30). A new request cancels the older links. Limits: 3 a hour per email (extra requests are
  silently ignored) and 10 a hour per IP (`429 too_many_attempts`).
- `POST /api/v1/admin/auth/reset-password` `{token, new_password}` returns `204`. The link
  works once; a used, expired or unknown link gives `422 invalid_reset_link`. On success all of
  that admin's sessions are signed out and their login lockout is cleared.
- `POST /api/v1/admin/auth/change-password` `{current_password, new_password}` (signed in)
  returns `204`. Wrong current password: `422 wrong_password` (counts towards the login
  lockout); same as the old one: `422 same_password`. Other sessions are signed out; the
  current one stays.
- Only a hash of each reset token is stored (`admin_password_resets`, migration 0010); the
  worker deletes links a day after they expire.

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
