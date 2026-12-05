# LABNA hybrid learning prototype

The review branch is `feature/t03-curriculum-lesson-engine`. Flutter owns the welcome, enrollment, authentication, onboarding, and student profile screens. Builds using `T03_HYBRID=true` open the React route as the default learning journey. Developers can build without that flag to use the Flutter fallback.

## Run the Flutter shell with FastAPI

Use a disposable local PostgreSQL database with the existing T01 and T03 migrations and synthetic seed data. Follow the [local database setup](../backend/README.md#synthetic-local-demo). Use the seeded school's slug below. The example uses `synthetic`.

```powershell
cd apps/student/hybrid
npm.cmd ci
npm.cmd run build
cd ..
flutter pub get
flutter build web --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic
cd ../../backend
uv sync --locked --python 3.13
$env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path '../apps/student/build/web').Path
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE = 'true'
uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/`, sign in as a synthetic student, open the journey, and select **عالم الاكتشاف**. The generated HTML is a Flutter asset and is ignored by Git. Rebuild it after modifying the frontend. FastAPI and Flutter share the same web origin. On mobile, stage the same asset before running Flutter with `T03_HYBRID=true` and the existing HTTPS API configuration. Native builds require their normal iOS or Android toolchain.

For local device-frame testing, run `npm.cmd run --prefix apps/student/hybrid frame` from the repository root after the Flutter web build. This stages a development-only frame around the same root app on the same origin. It shares the signed-in session and never starts a separate frontend service.

For the six-character registration demo, add `--dart-define=LABNA_LOCAL_DEMO_PASSWORDS=true` to the Flutter build and set `LUBNA_LOCAL_DEMO_PASSWORDS=true` in the local FastAPI process. The backend also requires a loopback browser request, the `synthetic` school, and a disposable loopback database named `lubna_dev_…`. Other schools and deployments retain the existing password policy.

## Activity adapter and ownership

- T02's original question renderer and progress presentation are based on the [pinned team implementation](https://github.com/lay0h/lubna-ai-learning/tree/1eaa1efe5c7b9b5004e9807125002d95c988c244/apps/web/src/features/discover-ai). The small adapter adds an asynchronous answer callback, an initial progress snapshot, a return-to-roadmap action, and a server outcome for the summary. The imported content metadata includes only the first activity's option labels and display copy. FastAPI supplies the prompts and feedback.
- Flutter owns the route allowlist, session error handling, progress identifiers, revisions, and replay IDs. Messages arrive through a dedicated `MessagePort` established once with the opaque-origin sandbox. The renderer can refresh worlds, start the fixed T02 lesson, advance to practice, and submit a validated item and choice. The page has no arbitrary network access, credentials, raw API URL, or general-purpose request command.
- FastAPI uses the existing classroom-scoped T03 contracts. The lesson intro, attempted items, correct items, mastery, and unlock states come from that API. The server snapshot exposes attempted/correct aggregates, so resuming displays saved status without reconstructing the student's last selected option. The browser fixture uses synthetic responses and checks renderer behavior independently of the service.
- The shared React shell renders the T02 Discovery and original T06 Colour Lab components through the same versioned adapter. Both return directly to their React roadmaps. Colour Lab persists practice evidence and does not grant lesson mastery or the Pixel Vision skill.

Challenge artwork is keyed by existing curriculum lesson IDs. The map draws a different prop for each station in a world, including locked stations. These illustrations are layered CSS rather than additional 3D scenes. The companion cue vocabulary covers arrival, world selection, challenge entry, encouragement, and celebration. Adding a cue changes presentation only. Correct-answer feedback and progression still come from the server.

## Visual comparison

| Current Flutter experience | Hybrid prototype |
| --- | --- |
| Central world hub and Flutter world maps | Five visible dioramas on an ascending trail. Phone and portrait tablet use an alternating vertical route. Wide layouts spread the same route across two rows. |
| Shared Flutter lesson controls | Discovery has a curved challenge path, dimensional nodes, and theme-specific prop artwork. The T02 questions use the original team renderer with LABNA styling. |
| Current saved avatar configuration in the Flutter avatar view | Same model, colors, and accessory configuration in a sandboxed scene. It changes placement between hub, roadmap, and activity, and reacts to server-confirmed correct answers. |

## Verification and asset production

`npm.cmd run build` type-checks the frontend and stages its sandboxed HTML. `npm.cmd test` uses local Microsoft Edge to render phone, iPad portrait and landscape, and desktop sizes and writes screenshots to the ignored local directory `design/hybrid-prototype/`. It exercises RTL, keyboard world selection, roadmap availability, correct and incorrect answers, the activity summary, and resumed progress. It uses an isolated synthetic host, so it does not write to PostgreSQL.

`node live-preview-test.mjs` runs from `apps/student/hybrid/` against loopback FastAPI and a disposable PostgreSQL database. To verify both activities and teacher sign-in, set `LABNA_HYBRID_REGISTRATION_FIXTURE` to a local JSON file containing `code` and `teacherPassword` for the synthetic school. Set `LABNA_HYBRID_TEST_PASSWORD` to a valid password for the synthetic student the test creates. Optionally set `LABNA_HYBRID_TEST_ORIGIN` to the loopback service origin. Without a registration fixture, the test signs in as the seeded `student`, so that profile must be fresh and the password must match. Keep all fixture files outside the repository.

The five dioramas reuse the approved layered T03 art. Only the Discovery beacon and existing mascot use live geometry. The prototype bundle inlines its artwork for offline sandbox loading and Vite flags its size. Reduced motion is respected and the beacon renders on demand. Native WebView performance, real device rendering, and assistive-technology behavior require device verification.

For production, model independently controllable foreground props for each world. Start with the Discovery smart device and token, the Vision lens and RGB tiles, the Language book and Arabic letter pieces, the Detective magnifier and evidence file, and the Prompt pencil and idea bulb. Use one approved isometric camera and shared matte and pearlescent materials. Export each hero prop with a separate pivot, a lower-detail glTF variant, and a WebP poster for the fallback. Load live props only when their world is active. Measure transfer size, first interaction time, and frame pacing on a physical iPad and a lower-memory phone before deciding which props can stay live.
