# Bearing Badal App

Customer app for Android and iOS. Expo SDK 57, React Native 0.86.3, React 19.2.3,
strict TypeScript 5.9.3 and Expo Router. This folder builds independently of `backend/`.

The SDK template now suggests TypeScript 6; 5.9.3 is deliberately retained for the selected
OpenAPI generator's TypeScript 5 peer requirement. Only TypeScript is excluded from Expo's
version recommendation check; strict compilation remains a required check. Router's peer
dependencies also require the SDK-selected gesture/animation packages, so they are pinned
even though the shell does not add custom animations.

## Current milestone

An interactive development-only demo includes login/password setup, bearing search with
brand/supplier filters, option selection, quantity validation, simulated availability,
demo quote confirmation, request history/status filters and Account/sign-out. All records
are synthetic and clearly labelled. No backend requests, real password changes or emails occur.

Live identity is now wired to customer auth routes with generated OpenAPI types, OS secure
token storage, serialized refresh rotation, profile display and minimum-version checking.
The local backend was not reachable during this integration pass, so verify it against a
running non-production API before connecting catalog and quote features. Regenerate the
customer types with `npm.cmd run api:types`. See [screen map](../docs/MOBILE_EXPERIENCE.md),
[V1 plan](../docs/APP_V1_PLAN.md), and
[delivery plan](../docs/MOBILE_PLAN.md).

## Preview without the backend

From this directory with the toolchain below active:

```powershell
npm.cmd run preview
```

Open **http://localhost:8081** and sign in with `demo.customer` / `demo-password`.
The login landing screen uses rich white, royal blue and silver, with the toothed silver bearing
behind a rounded silver login panel, username/password fields and one sign-in action. Password
visibility is available in the field.
The setup screen remains a separate prototype route; it is not linked from this login design.

Try bearing **6205**: SKF simulates available, NSK simulates unavailable. Enter a positive
whole-number quantity, check availability, then request a demo quote. Changing the option
or quantity clears the result. New requests appear in My Requests. Refreshing the page,
signing out or resetting sample requests restores the initial data.

`npm.cmd run preview:native` starts the same demo over LAN for a compatible Expo Go client.
Both devices must share a reachable network. This requires an Expo Go version supporting
SDK 57; use a development build when the client is incompatible. Browser preview is ready;
native builds and device validation are pending.

The preview launcher sets `EXPO_PUBLIC_DEMO_MODE=true` only for its process. Normal `npm start`
does not enable the demo. Release bundles disable it through `__DEV__`; staging/production
configuration rejects an enabled demo flag. These screens are UI prototypes until real
authentication and customer APIs are integrated.

## Toolchain

Use Node **24.21.0** and npm **11.19.0** locally and in CI/EAS. The version is recorded in
`.nvmrc`, `package.json` and `eas.json`.

A portable copy was installed for this workspace without changing the system Node installation.
In a PowerShell terminal, activate it for that terminal only:

```powershell
$env:PATH = "$env:LOCALAPPDATA\BearingsTooling\node-v24.21.0-win-x64;$env:PATH"
node --version
npm.cmd --version
```

From this directory:

```powershell
npm.cmd ci
Copy-Item -LiteralPath .env.example -Destination .env.local
npm.cmd start
```

Use `npm.cmd`/`npx.cmd` if PowerShell's execution policy prevents `.ps1` launchers. Dependencies
were installed during scaffolding; use `npm ci` on a fresh checkout. Run `npx expo install`
when adding dependencies, so Expo selects native-compatible versions.

## Connecting to the locally running backend

Set `EXPO_PUBLIC_API_URL` in `.env.local` to the backend origin, **without `/api/v1`**.
Restart Metro after changing it. These settings prepare the next authentication milestone;
the current app does not make backend requests.

| Device                                            | Example API origin              |
| ------------------------------------------------- | ------------------------------- |
| Android Studio emulator on the backend computer   | `http://10.0.2.2:8000`          |
| Physical Android or iPhone on the same network    | `http://<computer-LAN-IP>:8000` |
| iOS simulator on a Mac that also runs the backend | `http://127.0.0.1:8000`         |

A phone's `localhost` refers to the phone. For physical devices, the backend must listen on
`0.0.0.0:8000`, both devices must share a reachable network and Windows Firewall must allow
the connection on that network. VPNs/guest Wi-Fi can prevent access. Check the chosen address's
`/healthz` in the phone's browser first. An Expo tunnel forwards Metro, not the backend.

The backend operator can run their existing service with:

```powershell
uvicorn app.main:create_app --factory --reload --host 0.0.0.0 --port 8000
```

This project does not change backend code/configuration or provision its database.
Local HTTP is enabled only for development app builds. Staging and production require HTTPS.
If iOS refuses a numeric-IP HTTP URL, use a reachable local hostname or an HTTPS development
endpoint; validate on the actual device rather than broadening production transport settings.
Allow the development client's local-network permission when iOS asks.

## Development builds

The normal workflow uses a development build with `expo-dev-client`. Starting Metro alone
does not create that binary. For Android, build locally with an installed Android SDK:

```powershell
npx.cmd expo run:android
```

Or link the project to the owner's Expo account and use EAS:

```powershell
npx.cmd eas-cli@latest build --platform android --profile development
npx.cmd eas-cli@latest build --platform ios --profile development
```

The iPhone build requires Apple signing access and device registration. Windows does not run
Xcode or the iOS simulator. EAS account linkage, native cloud builds and store submissions
have not been performed.

The namespace `com.prismify.bearingbadal` and template icon assets are placeholders. Set the
owner's final `APP_ID_PREFIX` before creating signing credentials. Development, staging and
production use distinct app IDs/schemes. Set the environment API URLs in EAS; public URLs
are configuration, never secrets. Before a native build, pin a tested SDK-compatible EAS image;
if using Xcode 27, set `IOS_SCENE_SUPPORT=true` and verify its SDK 57 scene support on device.
EAS profiles are preparation, not production readiness. Do not publish this foundation shell.

## Checks

Foundation verification completed: strict typecheck, lint, Expo dependency validation and
21/21 Expo Doctor checks passed. Production JavaScript exports succeeded for Android and iOS
(also web), and production config was checked to exclude development HTTP allowances.
No native build or physical-device test has been run yet.

Initial Metro-reported Hermes bundle sizes are approximately 2.7 MB Android and 2.4 MB iOS.
These are JS/bytecode measurements, not installed or store download sizes. Router also bundles
framework assets, including an approximately 971 KB Material Symbols font; app-level tab marks
do not add an icon font. Record actual per-device native sizes after the first signed build.

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd run check:dependencies
npx.cmd --yes expo-doctor
npm.cmd run export:android
npm.cmd run export:ios
```

JS exports validate bundling, not native device compatibility. Meaningful authentication tests
will ship with the session implementation. Generated native directories, build output,
dependencies and local environment values are excluded from Git.

With the preview server running, `npm.cmd run test:preview` exercises the demo journey in a
390 × 844 browser viewport, checks access guards, quantity/result reset and history, and
asserts that no backend API requests or browser errors occur. It uses installed Chrome/Edge
or Playwright's browser; set `PREVIEW_BROWSER_PATH` if needed. Screenshots go to ignored
`.preview/`. Playwright is a development dependency and is not bundled into the app.

Login artwork: [silver bearing](assets/bearing-silver.png), generated with the built-in
imagegen tool using the supplied shape reference. The [asset note](assets/bearing-silver.md)
records the prompt and size. The image supplies the metal depth; the screen adds no glow,
decorative rings or rendering library.

## Dependency review

The initial npm audit reports upstream transitive advisories, including `node-forge`,
`braces` and `xcode`'s `uuid` dependency. Their current latest registry versions still include
affected releases. npm's suggested force-fix would downgrade Expo/React Native across major
versions, breaking this SDK baseline; it has not been applied. Review the full report with
`npm audit` and resolve/reassess these before a release. Passing Expo Doctor validates the SDK
dependency family, not the absence of security advisories.
