# Bearings Platform — Database Design

Companion to [REQUIREMENTS.md](REQUIREMENTS.md) and [ARCHITECTURE.md](ARCHITECTURE.md).
Status: v0.1 draft. Target: **PostgreSQL on Neon**, accessed through SQLAlchemy 2 async (asyncpg), migrations with Alembic.

---

## 1. Design Principles

| # | Principle | Why |
|---|---|---|
| 1 | **Stock lives in its own table** (`option_stock`), not on the option row. | BR-1. Customer search queries never touch it; only the availability service and admin code read it. Hard to leak by accident (a `SELECT *` or serializer on `bearing_options` cannot expose stock). |
| 2 | **Quote requests snapshot catalog data** (bearing number, brand, supplier, type). | Catalog changes later; a customer's history and the emails must still show what was requested at the time. |
| 3 | **Soft delete via `is_active`** for catalog and customers. No hard deletes of anything referenced by a quote. | History integrity. FKs use `ON DELETE RESTRICT`. |
| 4 | **Shared state in Postgres** (rate limits, sessions, WhatsApp state, outbox). | Multi-instance safe, no Redis needed in v1 (see ARCHITECTURE §4.10). |
| 5 | **Uniqueness enforced by the database**, not only by code. | Idempotency, duplicate webhook delivery, one phone number per customer, no duplicate catalog options. |
| 6 | **`timestamptz` everywhere, stored in UTC.** | NFR-9. |
| 7 | **Text + CHECK instead of native PG enums.** | Native enums are painful to alter in migrations; a CHECK constraint (or SQLAlchemy non-native enum) is easy to change. |

Conventions: primary keys are `uuid`, **UUIDv7** for better index locality: generated in the application (`uuid_utils.compat.uuid7`, since the backend runs on Python 3.12), with Postgres 18's built-in `uuidv7()` as the server default for rows inserted outside the app (e.g. manual fixes). Neon runs Postgres 18. Every table has `created_at`; mutable tables also have `updated_at`. Names are `snake_case`, tables plural.

## 2. Entity Relationship Overview

```mermaid
erDiagram
    admins ||--o{ customers : creates
    customers ||--o{ customer_phones : has
    customers ||--o{ auth_sessions : has
    admins ||--o{ auth_sessions : has

    brands ||--o{ bearing_options : "brand of"
    suppliers ||--o{ bearing_options : "supplied by"
    suppliers ||--o{ supplier_emails : notified_at
    bearings ||--o{ bearing_options : has
    bearing_options ||--|| option_stock : "stock (admin only)"

    customers ||--o{ availability_checks : makes
    bearing_options ||--o{ availability_checks : checked
    customers ||--o{ quote_requests : requests
    bearing_options ||--o{ quote_requests : "for"
    suppliers ||--o{ quote_requests : "supplier at request time"
    quote_requests ||--o{ quote_status_history : tracks
    quote_requests ||--o{ outbox : triggers

    customers ||--o{ whatsapp_sessions : "chat state"
    whatsapp_messages }o--o| customers : "from (inbound)"
    admins ||--o{ catalog_imports : runs
    admins ||--o{ audit_log : acts
```

## 3. Tables

Types: `uuid`, `text`, `int`, `bool`, `timestamptz`, `jsonb`. `citext` = case-insensitive text (extension). PK = primary key.

### 3.1 Identity & Access

**`admins`**

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext, unique, not null | login |
| password_hash | text, not null | argon2/bcrypt |
| full_name | text, not null | |
| role | text, not null, default `'admin'` | CHECK in (`admin`, `staff`) |
| is_active | bool, not null, default true | |
| last_login_at | timestamptz | |
| created_at / updated_at | timestamptz | |

**`customers`**

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext, unique, not null | **the login** (changed 2026-10-25; the `username` column was dropped) |
| phone_e164 | text, null | contact number from sign-up, not verified; CHECK E.164 format |
| company_name | text, null | optional (sign-up does not ask for it) |
| contact_name | text | |
| password_hash | text, null | argon2; NULL until the customer sets it, and after an admin reset |
| setup_code_hash | text, null | argon2 hash of the one-time setup code (see note) |
| setup_code_expires_at | timestamptz, null | default 7 days after issue |
| email_verified_at | timestamptz, null | set when a self sign-up verifies its email code |
| trial_ends_at | timestamptz, null | self sign-up: verification time + 5 days (7 before 2026-11-25); NULL for admin-created customers |
| approved_at / approved_by | timestamptz / uuid FK → admins, null | admin approval; admin-created customers are approved at creation |
| is_active | bool, not null, default true | FR-AUTH-2 |
| deactivated_at | timestamptz | |
| notes | text | admin-only |
| created_by | uuid FK → admins, null | NULL for self sign-up |
| created_at / updated_at | timestamptz | |

> **Access rule (BR-2 as changed 2026-10-25):** a customer may use the app when `is_active AND (approved_at IS NOT NULL OR trial_ends_at > now())`. Expiry is computed, never stored. The rule is applied in the request guard's SQL (every request), in login, set-password and token refresh (`app/modules/customers/access.py`). The WhatsApp bot must apply it too.
>
> **First login for admin-created customers (Q1 option c, hardened):** creating a customer (or an admin reset) issues a **one-time setup code** (e.g. `K7QM-3XPA-W9TD`), shown to the admin once and stored only as a hash. The customer enters email + setup code + a new password; the code is then cleared. Wrong codes count toward the same lockout as wrong passwords.

**`pending_signups`** (self sign-ups waiting for their email code; added 2026-10-25)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| email | citext, unique, not null | one pending sign-up per email; signing up again replaces it |
| phone_e164 | text, not null | CHECK E.164 format |
| password_hash | text, not null | argon2, computed at sign-up |
| code_hash | text, not null | HMAC-SHA256(pepper, email + 6-digit code) |
| code_expires_at | timestamptz, not null | 10 minutes after sending; indexed (purge) |
| attempts | int, not null, default 0 | wrong codes; the code stops working after 5 |
| last_sent_at | timestamptz, not null | resend cooldown (60 s) |
| created_at / updated_at | timestamptz | |

The customer row is created only when the code is verified (verify also requires the sign-up password, so a re-submitted sign-up by someone else cannot hijack the code). Rows whose code expired more than a day ago are purged by the worker's housekeeping. The code email goes through `outbox` (kind `signup_code`, no `quote_id`); never show those rows to admins.

**`customer_phones`** (WhatsApp identities; supports Q5: several numbers per customer)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| customer_id | uuid FK → customers, not null | |
| phone_e164 | text, not null | e.g. `+923001234567`; **partial unique index `WHERE is_active`**: an active number belongs to one customer, and a deactivated number can be reassigned without deleting history |
| is_active | bool, default true | |
| created_at | timestamptz | |

**`auth_sessions`** (one row per access + refresh token pair, app and admin panel; ARCHITECTURE §10 #2 decided: opaque, DB-backed tokens)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| customer_id | uuid FK → customers, null | |
| admin_id | uuid FK → admins, null | |
| access_token_hash | text, **unique**, not null | HMAC-SHA256(pepper, token); never the token itself |
| access_expires_at | timestamptz, not null | default 15 minutes |
| refresh_token_hash | text, **unique**, not null | HMAC-SHA256(pepper, token) |
| device_label | text | e.g. "Pixel 8". Not set at present: the API no longer accepts it (kept for a possible "signed-in devices" view) |
| created_at, last_used_at | timestamptz | |
| expires_at | timestamptz, not null | refresh expiry, sliding: customers 90 days, admins 12 hours |
| revoked_at | timestamptz | set on logout / admin revoke (FR-AUTH-4) |
| family_id | uuid, not null | same for every token in one login's rotation chain |
| replaced_by_id | uuid FK → auth_sessions, null | set when this token is rotated |

CHECK: exactly one of `customer_id`, `admin_id` is not null. Indexes: `(family_id)`, `(customer_id)`, `(admin_id)`.

Tokens are random and looked up by their HMAC, so a database leak alone does not yield usable tokens; passwords and setup codes use argon2 instead. Every request resolves the access token in one query joined to `customers` (or `admins`) **with `is_active = true`**, so deactivation applies on the next request even if a session was not revoked (FR-AUTH-2). `last_used_at` is written at most every 5 minutes.

Rotating refresh tokens: on refresh, lock the row (`FOR UPDATE`), revoke it, set its `replaced_by_id`, and insert a new row with the same `family_id`. **Reuse detection:** if a token that already has `replaced_by_id` set is presented again **more than 30 seconds** after its rotation, it was likely stolen, so revoke every row in that `family_id`. Within 30 seconds (an app firing two refreshes at once) the request is refused but the family is kept, so the user is not logged out. Logout revokes the device's whole family.

**`rate_limit_counters`** (shared state, FR-AUTH-5, FR-AV-4). A normal **logged** table, not `UNLOGGED`: on Neon, unlogged tables are emptied whenever the compute restarts or scales to zero, which would silently clear login lockouts. The volume is tiny, so logging costs nothing noticeable.

| Column | Type | Notes |
|---|---|---|
| key | text | e.g. `login:customer:acme`, `login-ip:1.2.3.4`, later `avail:cust:<id>:opt:<id>` |
| window_start | timestamptz | start of the fixed window |
| count | int, not null | incremented with `INSERT … ON CONFLICT DO UPDATE` |
| expires_at | timestamptz, not null | end of the window; indexed |
| PK | (key, window_start) | expired windows purged hourly by the worker |

### 3.2 Catalog

**`brands`**: `id`, `name` (citext, unique), `is_active`, timestamps.

**`suppliers`**: `id`, `name` (citext, unique), `is_active`, `notes`, timestamps.

> Trigram indexes on these names must be built on `(name::text)`: `gin_trgm_ops` does not accept `citext` (see §4).

**`supplier_emails`** (FR-MAIL-5)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| supplier_id | uuid FK → suppliers, not null | |
| email | citext, not null | |
| kind | text, default `'to'` | CHECK in (`to`, `cc`) |
| is_active | bool, default true | |
| unique | (supplier_id, email) | |

**`bearings`** (the bearing *number*; groups its options)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| number | text, not null | as displayed, e.g. `6205-2RS` |
| number_normalized | text, **unique**, not null | uppercase, non-alphanumerics stripped (`6205` + `2RS` → `62052RS`); maintained by app or generated column |
| description | text | optional (dimensions, category) |
| is_active | bool, default true | |
| timestamps | | |

> Whether `6205` and `6205-2RS` are the same bearing number or different ones depends on how your catalog is structured today; confirm with a sample of the real data before finalising the normalisation rule.

**`bearing_options`** (the variants a customer picks from: type / brand / supplier)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| bearing_id | uuid FK → bearings, not null | RESTRICT |
| brand_id | uuid FK → brands, not null | RESTRICT |
| supplier_id | uuid FK → suppliers, null | RESTRICT. At most one supplier per option; null: none (changed 2026-11-25, Q6) |
| type | text | e.g. `2RS`, `ZZ`, `open` |
| supplier_part_no | text | optional |
| city | citext, null, indexed | where the option is offered, e.g. `Lahore`; the customer city filter (FR-CAT-8, added 2026-10-27). Stored cleaned (`normalize_city`) |
| is_active | bool, default true | FR-CAT-7 hides inactive |
| timestamps | | |
| unique index | `(bearing_id, brand_id, supplier_id, coalesce(type, ''))` NULLS NOT DISTINCT | no duplicate options; no supplier counts as one value (migration 0009) |

**`option_stock`** (admin and availability service only)

| Column | Type | Notes |
|---|---|---|
| option_id | uuid PK, FK → bearing_options | 1:1 |
| qty | int, not null, default 0 | CHECK `qty >= 0` |
| price | numeric(12,2), null | CHECK `price >= 0`. Our selling price per piece, admin-only like `qty` (added 2026-11-25, Q8); null: not set |
| updated_at | timestamptz | |
| updated_by | uuid FK → admins, null | null for imports |

> Only `AvailabilityService`, `QuoteService` (re-check) and admin services may import the `OptionStock` model. Enforce this with an `import-linter` contract in CI, not just code review.
>
> Every option gets its `option_stock` row in the **same transaction** that creates the option (admin create and import). The availability service still treats a missing row as `qty = 0` (not available), never as an error.

### 3.3 Availability & Quotes

**`availability_checks`** (FR-AV-5; admin-only analytics and anti-probing)

| Column | Type | Notes |
|---|---|---|
| id | bigint identity PK | high volume, so a bigint is cheaper than a uuid |
| customer_id | uuid FK → customers, not null | |
| option_id | uuid FK → bearing_options, not null | |
| quantity | int, not null | CHECK > 0 |
| is_available | bool, not null | admin-only; never returned to anyone but the requesting customer as Yes/No |
| channel | text, not null | CHECK in (`app`, `whatsapp`) |
| source | text, not null, default `'check'` | CHECK in (`check`, `quote`). `quote` = the server-side re-check at quote creation (FR-Q-2) |
| created_at | timestamptz | |

The quote-time re-check is recorded here too and counts toward the same FR-AV-4 rate limits, so quote requests cannot be used to probe stock without limit.

Indexes: `(customer_id, option_id, created_at desc)` for probing detection; `(created_at)` for retention. This is the fastest-growing table: purge or partition by month after ~12 months (keep aggregates).

**`quote_requests`**

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| reference | text, **unique**, not null | `QR-000123`, from sequence `quote_reference_seq`; see the reference format note below |
| customer_id | uuid FK → customers, not null | RESTRICT |
| option_id | uuid FK → bearing_options, not null | RESTRICT |
| supplier_id | uuid FK → suppliers, null | RESTRICT. The option's supplier **at request time**, so admin supplier filters stay correct if the option's supplier changes later; null when the option had none (2026-11-25) |
| quantity | int, not null | CHECK > 0 |
| channel | text, not null | `app` / `whatsapp` |
| status | text, not null, default `'requested'` | CHECK in (`requested`, `quoted`, `closed`, `cancelled`) |
| is_backorder | bool, not null, default false | an **order request**: not available in that quantity, and the customer agreed that we order it (changed 2026-10-25; such a request is refused without consent) |
| reply_via | text, not null | `email` / `whatsapp`: how the customer wants our reply (added 2026-10-25). Different from `channel`, which is where the request came from |
| reply_to | text, not null | the email address or phone number at request time |
| customer_note | text | FR-Q-8 (could) |
| idempotency_key | text, not null | app: header value; WhatsApp: inbound message ID |
| **snapshot_bearing_number** | text, not null | copied at creation |
| **snapshot_brand** | text, not null | |
| **snapshot_supplier** | text, not null | |
| **snapshot_type** | text | |
| created_at / updated_at | timestamptz | |
| quoted_at / closed_at | timestamptz | set on transitions |
| **unique** | `(customer_id, idempotency_key)` | FR-Q-4: duplicate request returns the existing row |

Indexes: `(customer_id, created_at desc)` (history, BR-5); `(status, created_at desc)` and `(supplier_id, created_at desc)` for admin lists; unique on `reference`.

**Reference format:** build it as `'QR-' || lpad(n::text, 6, '0')` only while `n < 1000000`, otherwise use `n` as is. Never rely on `lpad` alone: it **truncates** longer values (`lpad('1234567', 6, '0')` = `'123456'`), which would produce duplicate references after ~1M quotes and break quote creation. In SQL: `'QR-' || CASE WHEN n < 1000000 THEN lpad(n::text, 6, '0') ELSE n::text END`.

**`quote_status_history`**

| Column | Type | Notes |
|---|---|---|
| id | bigint identity PK | |
| quote_id | uuid FK → quote_requests, not null | |
| from_status | text, null | null for the first row |
| to_status | text, not null | |
| changed_by_admin_id | uuid FK → admins, null | null = created by customer |
| note | text | |
| created_at | timestamptz | |

Index: `(quote_id, created_at)`.

### 3.4 Notifications (outbox)

**`outbox`** (ARCHITECTURE §4.4): all outbound work, email and WhatsApp

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| channel | text, not null | CHECK in (`email`, `whatsapp`) |
| kind | text, not null | e.g. `quote_internal`, `signup_code`; later others. `quote_supplier` rows exist only from before 2026-10-25 (supplier emails turned off; migration 0007 marked unsent ones failed) |
| quote_id | uuid FK → quote_requests, null | set for quote emails |
| payload | jsonb, not null | channel-specific, rendered at creation so later template changes do not alter history. Email: `{to:[…], cc:[…], subject, body_text, body_html}`. WhatsApp: `{to_phone, type, text \| template}` |
| status | text, not null, default `'pending'` | CHECK in (`pending`, `sending`, `sent`, `failed`) |
| attempts | int, not null, default 0 | |
| next_attempt_at | timestamptz, not null, default now() | exponential backoff |
| locked_until | timestamptz | lease while `sending`; an expired lease means the worker died and the row can be reclaimed |
| last_error | text | visible to admin (FR-ADM-7) |
| provider_message_id | text | email provider ID or Meta's outbound `wamid`, filled after sending |
| created_at / sent_at | timestamptz | |
| **unique** | `(quote_id, kind)` where `quote_id is not null` | at most one email of each kind per quote; blocks duplicates |

Since 2026-10-25 a quote has only the `quote_internal` email; supplier emails are no longer sent (`supplier_emails` stays as contact data).

Partial index: `(next_attempt_at) WHERE status IN ('pending', 'sending')`. Worker claim and resend rules: see §6.

### 3.5 WhatsApp

**`whatsapp_messages`** (**inbound only**: persisted first, then processed by a worker. Outbound replies go through `outbox`.)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| wa_message_id | text, **unique**, not null | Meta's message ID, so duplicate webhooks are ignored (FR-WA-7) |
| phone_e164 | text, not null | |
| customer_id | uuid FK → customers, null | null for unknown numbers |
| body | text | message text or button/list reply ID; avoid storing more than needed |
| status | text, not null, default `'received'` | `received`, `processed`, `ignored`, `failed` |
| received_at / processed_at | timestamptz | |

Index: `(status, received_at)` for the worker; `(phone_e164, received_at)`.

**`whatsapp_sessions`** (conversation state machine, one row per phone number)

| Column | Type | Notes |
|---|---|---|
| phone_e164 | text PK | |
| customer_id | uuid FK → customers, not null | |
| state | text, not null, default `'MENU'` | |
| context | jsonb, not null, default `'{}'` | e.g. `{"search_term":"6205","option_ids":[…],"chosen_option_id":"…","quantity":50}` |
| updated_at | timestamptz | |
| expires_at | timestamptz, not null | idle expiry (FR-WA-5); expired rows reset to `MENU` |

> `context` stores **option IDs and the quantity entered**, never stock.

### 3.6 Admin Support & Config

**`catalog_imports`** (FR-ADM-2, NFR-7)

| Column | Type | Notes |
|---|---|---|
| id | uuid PK | |
| admin_id | uuid FK → admins | |
| filename | text | |
| status | text | `previewed`, `applied`, `failed`, `reverted`. `failed` = rows became invalid between preview and apply (e.g. a brand was deactivated); nothing was written |
| rows_total / rows_ok / rows_error | int | `rows_error` counts rows, not messages |
| summary | jsonb | counts: bearings/options created and updated, stock updated, unchanged |
| error_report | jsonb | per-row errors `{line, column, message}`, first 1000 |
| rows | jsonb | the parsed file, so apply needs no re-upload; cleared once applied or failed |
| snapshot | jsonb | ids the apply created, and previous values of the rows it changed (option part no / active, stock, bearing description), to allow revert |
| created_at / applied_at / reverted_at | timestamptz | |

Import rules: brands and suppliers must already exist (a row naming an unknown one is an error, so no supplier is created without notification emails). Revert deletes the rows the import created (so re-importing the same file works like the first time); if anything references them by then (from B4: a quote or an availability check), it deactivates them instead. Only the most recent applied import can be reverted. Apply and revert take a transaction-scoped advisory lock (`pg_advisory_xact_lock`, safe behind PgBouncer) so imports never interleave.

**`audit_log`** (FR-ADM-6)

| Column | Type | Notes |
|---|---|---|
| id | bigint identity PK | |
| actor_type | text | `admin`, `customer`, `system` |
| actor_id | uuid | |
| action | text | `stock.update`, `customer.deactivate`, `quote.status_change`, … |
| entity_type / entity_id | text / uuid | |
| before / after | jsonb | |
| created_at | timestamptz | |

Index: `(entity_type, entity_id, created_at)`; `(actor_id, created_at)`.

**`app_settings`**: `key` (text PK), `value` (jsonb), `updated_at`. Used for e.g. `min_mobile_version` (NFR-10).

**Later:** `access_requests` (if Q3 chooses the request form).

## 4. Search Design (FR-CAT-1, 2, 5, 6)

Extensions (created in the first migration): `pg_trgm`, `citext`.

Indexes:
- `bearings(number_normalized)` unique B-tree for exact match and uniqueness.
- `bearings(number_normalized text_pattern_ops)` B-tree for prefix search. **Required:** Neon's default collation is `en_US.UTF-8`, under which the plain B-tree cannot serve `LIKE 'term%'`.
- `GIN (number_normalized gin_trgm_ops)` for fuzzy/contains matching.
- `GIN ((name::text) gin_trgm_ops)` on `brands` and `suppliers`. The cast is needed because `gin_trgm_ops` does not accept `citext`; query with `name::text ILIKE …` or trigram `%` so the index is used (pg_trgm matching is case-insensitive).
- `bearing_options(bearing_id)`, `(brand_id)`, `(supplier_id)` for joins and filters.

Query shape: normalise the user's term the same way as `number_normalized`, then `WHERE number_normalized LIKE :term || '%'` (prefix first), falling back to trigram `%` similarity; join options, brand and supplier; filter `is_active`; order by exact match, then prefix, then similarity; paginate. Customer search (changed 2026-10-27) returns one row per option, matches the term against the bearing number or the option's own brand (never the supplier), filters by `brand_id` and `city`, and returns the brand and city choices for the search. **No join to `option_stock` in any customer-facing search.**

## 5. How the Rules Map to the Schema

| Rule | Database support |
|---|---|
| BR-1 no stock to customers | Separate `option_stock` table; customer repositories never join it; `availability_checks.is_available` is not exposed beyond Yes/No to the requester. |
| BR-2 approved (or in-trial) customers only | `customers.is_active`, `approved_at`, `trial_ends_at` (access rule above), `customer_phones.is_active`; checked on every request; `auth_sessions.revoked_at`. |
| BR-3 email to us | `outbox` row created in the same transaction as the quote; `unique (quote_id, kind)`. |
| BR-5 own history only | All customer reads filter `customer_id`; index `(customer_id, created_at)`. |
| FR-Q-4 idempotency | `unique (customer_id, idempotency_key)`; `whatsapp_messages.wa_message_id` unique. |
| FR-AV-4 anti-probing | `availability_checks` (including quote-time re-checks, `source = 'quote'`) + `rate_limit_counters`. |
| Q2 / FR-AV-6 order requests | `quote_requests.is_backorder` (only with the customer's consent). |

## 6. Transactions & Concurrency

- **Create quote** (single transaction): check customer active → check rate limit → read stock (`option_stock`, missing row = 0) → insert `availability_checks` (`source = 'quote'`) → insert `quote_requests` (snapshot columns incl. `supplier_id`, reference from sequence) → insert `quote_status_history` → insert `outbox` rows → commit. On unique violation of `(customer_id, idempotency_key)`, load and return the existing quote.
- **Stock is not reserved or decremented by a quote request** (the sale still happens offline). Stock changes only through admin edits or imports. Confirm this with the business.
- **Outbox worker** (lease-based; no database transaction is held open during the provider HTTP call, which would tie up a pooled Neon connection):
  1. **Claim** in a short transaction: `UPDATE outbox SET status='sending', locked_until=now() + interval '5 minutes', attempts=attempts+1 WHERE id IN (SELECT id FROM outbox WHERE (status='pending' AND next_attempt_at <= now()) OR (status='sending' AND locked_until < now()) ORDER BY next_attempt_at FOR UPDATE SKIP LOCKED LIMIT n) RETURNING *`. The second condition reclaims rows whose worker crashed mid-send.
  2. **Send** via the adapter, outside any transaction.
  3. **Finish** in a short transaction: `sent` (+ `sent_at`, `provider_message_id`), or back to `pending` with a backoff `next_attempt_at` and `last_error`, or `failed` after the max attempts.
- **Resend from admin (FR-ADM-7):** reset the **existing** row (`status='pending'`, `next_attempt_at=now()`, `locked_until=null`). Never insert a new row; that would violate `unique (quote_id, kind)`.
- **Rate-limit counters:** one atomic `INSERT … ON CONFLICT (key, window_start) DO UPDATE SET count = count + 1 RETURNING count`.

## 7. Neon-Specific Notes

- Application and worker use the **pooled** URL; Alembic uses the **direct** URL (NFR-B3).
- Pooled connections run PgBouncer in transaction mode: no session-level state (`SET`, advisory locks held across transactions, `LISTEN/NOTIFY`); asyncpg statement cache disabled.
- `CREATE EXTENSION pg_trgm, citext` runs in the first migration; both are supported on Neon.
- Use **Neon branches** for dev and staging: one branch per environment, plus short-lived branches for CI/integration tests.
- Enable point-in-time restore on the production project and document the restore steps (NFR-7).
- Scale-to-zero on production is optional; disable it if cold-start latency affects WhatsApp replies.

## 8. Volume Estimates and Retention (assumption; see Q12)

| Table | Rough size (v1 scale) | Retention |
|---|---|---|
| bearings / bearing_options | tens of thousands | permanent |
| quote_requests | low thousands per day at peak, so ~1M per year worst case | permanent |
| availability_checks | several times the quote volume | purge / partition after 12 months, keep aggregates |
| outbox | 2 email rows per quote + 1 per WhatsApp reply | archive `sent` rows after 90 days |
| whatsapp_messages (inbound) | high | purge bodies after 30–90 days; keep IDs for dedupe |
| rate_limit_counters | small | purge expired windows hourly |
| audit_log | moderate | permanent (or archive after 2+ years) |

All of this is comfortably within a single Neon Postgres instance; no partitioning is needed at launch except as a later option for `availability_checks`.

## 9. Migration Order (Alembic)

1. Extensions, `app_settings`, sequences.
2. `admins`, `customers`, `customer_phones`, `auth_sessions`, `rate_limit_counters`.
3. `brands`, `suppliers`, `supplier_emails`, `bearings`, `bearing_options`, `option_stock`, `catalog_imports` (import is needed with the catalog, FR-ADM-2).
4. `availability_checks`, `quote_requests`, `quote_status_history`, `outbox`.
5. `whatsapp_messages`, `whatsapp_sessions`.
6. `audit_log`.
7. Search indexes (trigram GIN) last, so initial data import is faster, or build them concurrently.

Step-to-phase mapping: see [BACKEND_PLAN.md](BACKEND_PLAN.md).

## 10. Decisions That Change This Schema

| Open item | Schema impact |
|---|---|
| Q1 login method | Implemented as (c) with a one-time setup code (`setup_code_hash`, `setup_code_expires_at`). Another choice changes only the credential columns on `customers`. |
| Q2 quote when unavailable | Resolved 2026-10-25: `is_backorder` marks an order request the customer agreed to. |
| Q5 several users per customer company | Today: one customer = one login, but several WhatsApp numbers. If real multi-user is needed, add `customer_users` and move credentials and sessions there. |
| Q6 several suppliers per option | Replace `bearing_options.supplier_id` with an `option_suppliers` join table and send one email per supplier. |
| Q7 stock source | If synced from an ERP: add `external_ref` on `bearing_options` and a sync log; `option_stock` stays as is. |
| Q8 prices | Add prices only in an admin-controlled table; none in v1. |
| Q11 quotes with a price or PDF | Add `quote_responses` (amount, currency, valid_until, file reference). |