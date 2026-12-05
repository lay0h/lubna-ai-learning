# LUBNA | لُبنى

The T01 Flutter prototype supports Arabic RTL on phones and tablets. It uses a single-column layout below 760 logical pixels and a split layout at wider sizes. The bundled WebGL 2 scene renders the approved white robot with customizable body, lighting and eyes, five accessories, flight and drag rotation. The original GLB is kept alongside the scene.

## Run against FastAPI

The default app uses the real T01 API. Set the school slug to an existing development school with synthetic accounts and an enrollment code. The Flutter build takes only public API and school configuration. Database settings stay in the backend’s ignored `.env`.

In PowerShell, from the repository root:

```powershell
cd apps/student
flutter pub get
flutter build web --dart-define=T01_SCHOOL_SLUG=synthetic-dev
cd ../../backend
uv sync --locked --python 3.13
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/` for the app or `http://127.0.0.1:8765/docs` for Swagger. Serve Flutter and the API from the same origin for the web session cookie. Web builds default to the page origin. Set `--dart-define=T01_API_BASE_URL=https://api.example.test` to specify a base URL explicitly. On web it must match the page origin. Use HTTPS outside the loopback development setup.

On a Mac with Xcode, run the native app from `apps/student/` with an HTTPS API address reachable by the iPhone or iPad:

```sh
flutter devices
flutter run -d YOUR_DEVICE_ID --dart-define=T01_API_BASE_URL=https://api.example.test --dart-define=T01_SCHOOL_SLUG=synthetic-dev
```

The web client uses an HttpOnly cookie. Native uses OS-backed secure storage for the opaque bearer token. Reloading the app checks the session with FastAPI before restoring a profile. Flutter stores neither passwords nor classroom codes.

## Isolated mock development

Use Flutter 3.50.1 or later with Dart 3.14 or later. From `apps/student/`:

```sh
flutter pub get
flutter run -d chrome --dart-define=T01_USE_MOCK=true
flutter analyze
flutter test
```

The browser uses an iframe and Android and iOS use a native WebView. Avatar rendering requires WebGL 2. Running on iPad requires macOS and Xcode, and running on Android requires the Android SDK.

## Device Preview

Run the separate debug preview from `apps/student/`:

```sh
flutter run -d chrome -t lib/device_preview.dart --dart-define=T01_USE_MOCK=true
```

The preview starts in iPad Pro portrait. Use the device and orientation controls above the frame to change the viewport while keeping the current screen and mock session. The preview uses the live app and its interactive avatar inside simulated bezels and safe areas. Use an iOS device or simulator to test native rendering.

## Mock classroom access

In debug mock mode, use `student` or `teacher` with password `demo1234` and registration code `LUBNA4`. Mock accounts and profiles reset when the app restarts. The production app and release builds use FastAPI.

## Browser end-to-end check

`test/e2e/t01_browser.cjs` launches headless Edge, establishes a synthetic session through the registration API, and opens Flutter to verify session restoration, the live WebGL avatar, and HttpOnly cookie revocation. The live Flutter widget test covers the registration form, onboarding persistence, returning sign-in, avatar editing, and teacher classroom switching. Start the same-origin backend as above. Use a fresh synthetic fixture for each run with `origin`, `school`, `code`, `teacherPassword`, `studentPassword`, and an unused `student` username. The synthetic teacher must have two memberships. Keep the fixture outside Git and pass it without printing it. Set `LUBNA_E2E_BROWSER` if Edge is installed outside its default Windows path.

```powershell
cd apps/student
Get-Content -LiteralPath $env:LUBNA_E2E_FIXTURE -Raw | node test/e2e/t01_browser.cjs
# Point LUBNA_E2E_FIXTURE to a fresh synthetic fixture for this run.
flutter test test/e2e/live_t01_test.dart
```

The Flutter widget integration test uses the same fixture file. It drives both roles through the real API and uses a substitute avatar view and in-memory secure-storage test adapter. Keep the backend running when executing either test.

Mock sessions expire 30 minutes after sign-in and are invalidated on sign-out. Both demo roles belong to the same demo classroom, and the mock checks role and membership before opening protected screens. To exercise the connection error and retry flow, start the app with `--dart-define=T01_MOCK_FAIL_FIRST_REQUEST=true`. The first valid access submission then fails once and can be retried.
