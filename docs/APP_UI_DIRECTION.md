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

The hero contains the logo, a large silver bearing and a small editorial caption. The bearing sits behind the opaque credential dock to give depth through overlap. The dock contains a short introduction, labelled fields, one primary sign-in action and the password-setup link.

Measure the usable viewport after safe areas and the form content. Give the hero only the remaining height so the normal iPhone portrait layout fits without scrolling or bounce. The dock grows to use the remaining space; its content determines the minimum height. A single outer scroll view keeps fields and actions reachable on short screens and with larger text. Do not shrink input targets or lock the form inside a second scroll view to preserve a fixed ratio.

## Catalogue

Use a logo/account header, short title, search field and adjacent filter button. The main screen stays focused on browsing. Brand and bearing-family filters open in a bottom sheet with draft selections: Apply commits, Close discards, and Reset clears the draft. Applied criteria remain visible beside a Clear action.

Cards are text-only: model number, bearing family, dimensions, directional arrow, then a full-width blue-tinted footer with brands and matching option count. Search and brand filtering must match the same eligible option. An empty result offers a reset action. Live catalog integration will derive filter choices and dimensions from the API contract rather than parsing the preview descriptions.

## Consistency and accessibility

Keep the same fonts, icon stroke, action hierarchy and surface colors on details, requests and account pages. Maintain readable contrast, visible field focus, labelled icon buttons, radio selection semantics, Android modal dismissal, safe-area spacing and scroll access at small widths and larger text sizes.

## Preview presentation

At the product owner's request, preview banners, sample-account badges and simulation disclaimers are removed from customer-facing screens. This is a visual presentation decision. The development-only sample mode, synthetic data, no-backend-call behavior and production guard remain in place. Credentials and preview setup belong in development documentation. Do not add claims that emails were delivered or that live backend integration has been completed.

## Request history and navigation

Requests are past submissions, with no customer-facing status tracking. Search references/bearings and filter by brand, type and an inclusive requested-quantity range. Reuse white card bodies and blue-tinted quantity/date footers. Amount refers to quantity, not price.

Back controls pop the current stack entry. Native stack screens enter from the right and exit towards the right on back. Use a safe destination fallback for direct links, and dismiss to the relevant tab for completed flows.
