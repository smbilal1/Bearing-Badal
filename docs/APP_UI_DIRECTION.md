# Bearing Badal — app UI direction

The customer app uses warm whites, silver, dark typography and a restrained royal-blue accent. The visual reference informs spacing, rounded surfaces and hierarchy. The Bearing Badal identity remains the stacked DynaPuff wordmark and silver bearing artwork.

## Shared foundation

- Source of truth: `Bearing-Badal-App/src/theme/tokens.ts`. Login and signed-in screens use the same palette; there is no separate login palette.
- Background: warm white `#F5F4F1`. Main surfaces: white `#FFFFFF`. Inputs: quiet silver `#F3F4F5`.
- Royal blue `#2557D6` identifies primary actions, focus and selected navigation. Card footers use `#EAF0FC` to separate option metadata from the bearing identity.
- DynaPuff belongs to the wordmark. Use the bundled DM Sans regular, medium, semibold and bold weights for all interface text.
- Screen padding: 24 px. Surface padding: approximately 20–26 px. Section spacing: 24 px; related items: 8–16 px.
- Cards use 24 px corners, fields/buttons about 16 px, and docks/sheets 32 px. Keep radii consistent with component size.
- Use crisp vector icons, subtle surface separation and clear spacing. Avoid decorative glows, thick outlines, strong shadows and repeated nested boxes.

## Login

The hero contains the logo, a large silver bearing and a small editorial caption. The bearing sits behind the opaque credential dock to give depth through overlap. The dock contains a short introduction, labelled fields, one primary sign-in action a Create account link and a secondary password-setup/reset route.

Measure the usable viewport after safe areas and the form content. Give the hero only the remaining height so the normal iPhone portrait layout fits without scrolling or bounce. The dock grows to use the remaining space; its content determines the minimum height. A single outer scroll view keeps fields and actions reachable on short screens and with larger text. Do not shrink input targets or lock the form inside a second scroll view to preserve a fixed ratio.

## Search-first home and results

Updated flow: 27 October 2026; see [V1 plan](APP_V1_PLAN.md). Keep the logo/account header and a clear search field. Before searching, show a short app introduction and three useful steps, led by "Enter a bearing number to search". No default catalogue, product grid or decorative filler cards.

After a non-empty query, show paginated text-only cards with only bearing name/number and one brand. A subtle blue-tinted brand footer can preserve the theme; remove dimensions, family summaries and multi-brand/option-count footers. Keep the arrow and generous tap area.

City/company filters open in a bottom sheet. Apply commits draft selections, Cancel discards and Reset clears. Only offer choices supported by the full matching result set, with unavailable combinations disabled and selected criteria easy to clear. Do not build choices from one loaded page or a global brand list.

## Signup, quantity and quote surfaces

Login uses email/password and a Create account link. Signup collects email, password and mobile; the current backend verification step gets a matching simple code screen. Keep the existing responsive dock, DM Sans and DynaPuff logo. Allow scroll when signup, keyboard or large text needs it.

Quantity is the visual focus of bearing detail: a large central editable integer, restrained vertical snapping selector and accessible increment/decrement controls. Keep identity above and availability plus Request quote below. Distinguish checking, unavailable and error without stock counts or distracting animation. Use virtualized/bounded values and avoid fighting the page's scroll gesture.

Request quote opens a concise Email/WhatsApp choice sheet showing the destination. Include explicit ordering consent when unavailable. Show a persisted reference after success. Approval expiry uses a calm dedicated pending-approval state with support/retry/logout, not a generic connection error.

## Consistency and accessibility

Keep the same fonts, icon stroke, action hierarchy and surface colors on details, requests and account pages. Maintain readable contrast, visible field focus, labelled icon buttons, radio selection semantics, Android modal dismissal, safe-area spacing and scroll access at small widths and larger text sizes.

## Preview presentation

At the product owner's request, preview banners, sample-account badges and simulation disclaimers are removed from customer-facing screens. This is a visual presentation decision. The development-only sample mode, synthetic data, no-backend-call behavior and production guard remain in place. Credentials and preview setup belong in development documentation. Do not add claims that emails were delivered or that live backend integration has been completed.

## Request history and navigation

Requests are past submissions, with no customer-facing status tracking. Search references/bearings and filter by brand, type and an inclusive requested-quantity range. Reuse white card bodies and blue-tinted quantity/date footers. Amount refers to quantity, not price.

Back controls pop the current stack entry. Native stack screens enter from the right and exit towards the right on back. Use a safe destination fallback for direct links, and dismiss to the relevant tab for completed flows.
