# Customer app screen map

Date: 11 October 2026
Scope: `Bearing-Badal-App/` only. Backend work belongs to its separate workflow.

## Navigation and journey

```text
Start -> minimum-version check -> restore/validate saved session
  |
  +-> signed out: Login <-> Set password (new account/admin reset)
  |
  +-> signed in: Search | My Requests | Account
                  |
                  +-> Bearing detail -> Choose option -> Enter quantity
                                                        |
                                                        +-> Check availability
                                                             |
                                                             +-> Request quote
                                                                  |
                                                                  +-> Reference/confirmation
                                                                       -> Request detail
```

No public registration, supplier portal, checkout, payment or customer stock-count screen.
The current shell implements only introductory tab screens; auth guards arrive with identity.

| Screen | Purpose | Essential states | API readiness |
|---|---|---|---|
| Login | Username/password; link to set password | Submitting, invalid credentials, throttled, offline | Existing |
| Set password | Username/setup code/new password | Validation, invalid/expired code, disabled account | Existing |
| Search | Bearing number/brand/supplier and filters | Loading, empty, results, pagination, error | Customer routes pending |
| Bearing detail | Active options grouped by number | Loading, missing/discontinued option, error | Pending |
| Quantity check | Positive whole quantity and explicit Yes/No | Checking, available, unavailable, rate limit, offline | Pending |
| Quote confirmation | Persisted reference and next action | Submitting, confirmed, uncertain network outcome | Pending |
| My Requests | Personal history with statuses | Loading, empty, paginated history, refresh/error | Pending |
| Request detail | Snapshot of option, requested quantity, dates/status | Loading, inaccessible/missing request, error | Pending |
| Account | Own company/contact details, logout, support | Loading, offline, logout | Profile/logout existing |
| Update required | Explain required store update | Required version, store action, retry | Minimum-version endpoint existing |

## Product behavior

- The first login uses the admin-issued setup code to choose a password. Password resets use
  that same screen after the admin issues another code. Never collect a public sign-up.
- Do not expose catalog/private data before session validation. Offline does not automatically
  delete the saved session, but cannot grant new access or verify current availability.
- Customer quantities are displayed; stock quantities never reach customer UI or logs.
- Each option or quantity change clears availability. Checking is always a deliberate action.
- Keep one quote idempotency key through retries. Show confirmation after the server acknowledges
  persistence, not after a button press or a locally queued request. No automatic offline submission.
- Pricing and sale completion happen outside the app. Status is informational, controlled by
  the backend. History is restricted to the authenticated customer.
- Backorders follow the final server policy. Direct contact is the working access-request default;
  support contact information still needs the business's actual details.

## Initial visual direction

The development-only preview now implements these screens with labelled synthetic data.
Run `npm run preview` in `Bearing-Badal-App` and choose Explore demo. Availability outcomes
are fixed fixtures; quotes exist only in memory and no emails are sent. Review the journey
now, then replace fixtures with the agreed customer API contracts once the backend runs.
Live auth/session restore, network/error states, pagination and native-device checks remain
integration work. Production confirmation must still wait for server persistence.

Use system fonts, a light neutral background, white cards, deep teal primary color, generous
spacing and clearly labelled tabs. Keep screen layouts responsive for phones/tablets and
accessible at large text sizes. Shared primitives are `Screen`, `Typography` and `Card`;
forms/buttons/loading/error components follow with the features that need them.

App naming currently uses **Bearing Badal**, matching the repository. Icons/identifier namespace
remain placeholders until business branding is supplied. English initially; isolate copy as
the feature set grows and preserve the option of later Urdu/RTL support.
