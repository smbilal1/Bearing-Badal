# Admin portal v1

Updated: 28 October 2026. The user authorised the web admin portal after the customer app.
Code: `Bearing-Badal-Admin/`. Backend and mobile changes remain separate work.

## Implemented scope

1. Separate admin login, backend role checks, encrypted HttpOnly cookie session and server proxy.
2. Operational overview using real admin totals and records; no invented analytics.
3. Customer approvals during or after the server trial, account creation, contact editing,
   activation/deactivation, credential reset, session revocation and linked WhatsApp numbers.
4. Bearings, brands and suppliers; configurations by brand/supplier/type/city; exact stock
   editing confined to the admin audience; deactivate rather than delete.
5. Searchable, paginated quote list; detailed filters; internal status transitions/history;
   reply preference and manual reply links; business-inbox email delivery records; CSV export.
6. CSV/XLSX import preview, validation/error report, apply and latest-import reversal.
7. Minimum supported mobile version management and staff permission restrictions.
8. Responsive desktop/mobile navigation, shared typography/palette, form validation,
   accessible native dialogs, loading, empty and failure states.

## Verification and launch

- Typecheck, lint, production build and an isolated browser/contract suite are required.
- Run against a migrated development backend; create a real admin through the backend CLI.
  Verify approvals on the customer app, stock changes, imports and quote delivery end to end.
- Agree five-day trial configuration and existing-account handling with the backend owner.
- Replace fake email sending before release. Email resend, general audit listing and analytics
  need backend endpoints before adding their UI.
- Deploy one Node process behind HTTPS initially. Review proxy IP handling, session-key
  management and a full nonce CSP. Use shared refresh coordination before multiple instances.
- Test keyboard navigation and actual Safari/iOS/Android browsers before production release.

The portal README records commands, file responsibilities, backend gaps and deployment limits.
