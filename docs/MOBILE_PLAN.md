# Mobile delivery checklist

Updated: 27 October 2026. The authoritative scope is [APP_V1_PLAN.md](APP_V1_PLAN.md); original invite-only/grouped-card/explicit-check instructions are superseded. Stack: [ADR 0001](adr/0001-mobile-expo-stack.md). This work remains customer-app only; web admin comes later.

## Current state

The existing app foundation, theme and synthetic journey are reusable. Its username auth models and catalogue/quote UI predate the revised backend. Historical successful exports/preview tests do not validate the new flow. See [backend audit](APP_BACKEND_AUDIT.md) for source review and current test evidence.

## Work order

1. Regenerate customer API types. Update demo for email signup/login, verification and five-day approval states; implement the new screen map using existing primitives.
2. Validate live signup, verification email, login/session restore, access expiry and admin approval. Backend must use five days, not its current seven-day default.
3. Integrate search-only home and single-brand cards; resolve exact option identity and city/company meaning. Require result-scoped filter metadata across all pages before shipping these filters live.
4. Add editable vertical quantity selection and debounced settled-value availability. Validate request counts against existing anti-probing budgets. No stock-count retrieval or polling.
5. Integrate reply-channel selection, unavailable consent, idempotent submission and personal request history. Confirm business email delivery; replies are manual.
6. Test signed Android/iOS builds on devices, finalize support/privacy/store material and run a small pilot.

## Dependencies and completion criteria

- Real email sender and worker configuration: required both for signup verification and quote notifications.
- Five-day server policy plus exact deadline/late-approval tests; existing account deadlines require an explicit backend rollout decision.
- City data, filter API and result-scoped choices; company/brand/supplier mapping agreed against real catalogue data.
- No lost variants or arbitrary supplier selection when adapting grouped backend results to single-brand cards.
- Live history filter strategy must cover the complete history, not only the first page.
- Each phase: relevant tests, app lint/typecheck and revised preview smoke checks. Before pilot: secure sessions, cache isolation, rapid-input cancellation, unavailable consent, duplicate-safe retries, migration verification and delivered business email.

Use the existing local development setup in the [app README](../Bearing-Badal-App/README.md). The current preview is synthetic and may still show the old journey until phase 1 is implemented. No backend implementation or web admin work is part of this document update.
