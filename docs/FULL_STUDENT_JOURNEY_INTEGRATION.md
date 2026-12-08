# LABNA Full Student Journey: Integration Status

This worktree keeps the existing Flutter T01 entry and embeds the hybrid React learning experience after student authentication. It does not create a second sign-in system or database. The Full Journey Preview is a local-development configuration that requires a dedicated loopback PostgreSQL database named `lubna_preview_*`, a synthetic school, and a debug Flutter web build. The server refuses non-loopback clients while the flag is enabled. The shared Supabase project is not used.

## World status

| World | Current integrated experience | Status and limitation |
| --- | --- | --- |
| Discover AI | DA-01 through DA-04 short visual lessons. The full preview routes through authenticated student APIs and persists their synthetic attempts. | Integrated for local preview. The source includes educator-review curriculum drafts; runtime approval status must be confirmed before any non-preview rollout. |
| Visual Intelligence | Original T06 five-screen VI-01 experience is mounted as one lesson: through-eyes, pixel discovery, Colour Lab, resolution, and skill-unlocked. | VI-01 is playable. Four additional T05–T08 roadmap stations have labels but are explicitly unfinished and cannot be opened. Full Preview does not invent or unlock content that is absent. |
| Language Lab | LL-01 to LL-05, including the actual BPE demo, book-frequency/co-occurrence exploration, deterministic context experiments, next-word exploration, and final challenges. | Integrated. LL-05 transitions to AI Detective. The protected challenge logic remains server-side. |
| AI Detective | T11 V2's three investigation stations, 18 scenarios, and final secret message. | Integrated on the current local branch. All stations are open only in Full Journey Preview; ordinary student progression remains server-authoritative. |
| Prompt Lab | T12 V2's five stations and 14 challenges with server-validated interactions. | Integrated on the current local branch. Draft knowledge exports remain educator-review material and are not enabled as tutor RAG. |

The React shell receives the signed-in student's saved avatar configuration from Flutter and renders the same companion through the journey. The existing T01 registration, sign-in, onboarding, profile persistence, and session routes remain the entry flow. There is not yet an approved cross-world closing scene: LL-05 has its authored transition to Detective, while Prompt Lab has its own local closing message. No new final educational dialogue was invented.

## Backend and curriculum boundaries

- Learning attempts and hints use existing T03 `LessonProgress`, `ActivityAttempt`, and `ActivityHint` APIs and school/classroom/membership authorization. Discovery Preview Mode's in-memory path remains a separate developer tool; Full Journey Preview uses the authenticated student route so synthetic evidence is persistent and resettable.
- Full Journey Preview bypasses prerequisites and teacher-approval gates only in a dedicated loopback `lubna_preview_*` database. It is unavailable on other hosts and cannot point at Supabase or a `lubna_dev_*` database. It does not change the normal progression policy.
- Full Preview's reset endpoint deletes only the current student's synthetic lesson progress, attempt, and hint rows, then clears that student's local Discovery preview state. A least-privilege database role used for this local mode needs `DELETE` on those three learning tables, in addition to normal T03 runtime grants. Keep that grant inside the disposable preview database. RLS remains enabled and the route still scopes deletion to the authenticated membership.
- The current curriculum release catalog is not a complete publication of every redesign package. The five world maps are registered; an unfinished station stays marked unplayable. Educator-review knowledge, misconception, scenario-map, and assessment materials are not promoted to tutor context. No answer keys are sent to the browser or RAG corpus.
- T13 adaptive decisions, T14 facial movement detection, and a production T16 teacher-approval contract are not implemented here. T03 currently recognizes the approval-required state. T13/T16 team branches are not modified. T18 must confirm curriculum publication/version rules, runtime grants and RLS, evidence retention, and shared API identity contracts before deployment.

## Local preview setup

These commands use PowerShell. They require a local PostgreSQL service and a new disposable database; do not substitute a Supabase URL or a persistent development database. The current work environment has no local PostgreSQL service, so these commands have not been run here and there is no live preview URL at this time.

1. Create an empty database named `lubna_preview_full_journey` in local PostgreSQL. From the repository root in one PowerShell window, point **both** database URLs at that local database, generate a local-only key, migrate, and seed:

   ```powershell
   $env:LUBNA_DATABASE_URL = 'postgresql+psycopg://postgres:<LOCAL_PASSWORD>@127.0.0.1:5432/lubna_preview_full_journey'
   $env:LUBNA_MIGRATION_DATABASE_URL = $env:LUBNA_DATABASE_URL
   $env:LUBNA_T01_SECRET_KEY = (& python -c 'import secrets; print(secrets.token_urlsafe(48))')
   $env:LUBNA_FULL_JOURNEY_PREVIEW = 'true'
   Set-Location backend
   uv run --locked alembic upgrade head
   uv run --locked python -m app.services.seed
   ```

   Replace `<LOCAL_PASSWORD>` only with the local PostgreSQL password. Do not put secrets in the repository, command documentation, screenshots, or issue comments.

2. In the same PowerShell window, build Flutter, then launch FastAPI to serve the Flutter build and API from one origin:

   ```powershell
   Set-Location ..\apps\student
   flutter build web --debug --no-pub --no-web-resources-cdn --dart-define=LABNA_FULL_JOURNEY_PREVIEW=true --dart-define=T01_SCHOOL_SLUG=synthetic
   Set-Location ..\..\backend
   $env:LUBNA_FLUTTER_WEB_DIR = (Resolve-Path ..\apps\student\build\web).Path
   uv run --locked uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```

   Keep the one-time seed output locally. Register a new student at the welcome flow with the generated classroom code, or sign in as the seeded synthetic student. The teacher account and all records are synthetic. To enable the preview's progress-reset button with a separate restricted runtime role, grant that role the T03 runtime permissions plus `DELETE` on `lubna.lesson_progress`, `lubna.activity_attempts`, and `lubna.activity_hints` in this disposable database only; do not add this grant to shared Supabase.

4. Open **http://127.0.0.1:8000/**. The same-origin URL serves Flutter, the embedded React journey, and FastAPI. The preview reset control appears only in this build and resets the current synthetic student's learning progress.

## Current verification and blockers

- Team branch audit used the remote-tracking refs already present in this checkout; `.git` is read-only here, so the refs could not be refreshed from origin. The observed heads were T02 `1eaa1ef` (Dec 4), T06 `28735cb`, T11 `d76b3d7`, T12 `eae5d13`, T05 `75bbc66`, T07 `cc9b31c`, T13 `cddf2e8`, T15 `f27110b`, and T16 `2a3c502` (Dec 6). T06's original VI-01 screens are reused; the V2 T02, T11, and T12 student routes use the newer local content packages rather than replacing the older standalone branch UIs. T05 currently owns a standalone dataset library and T07's latest observed commit is planning documentation, not additional playable Visual Intelligence stations. Those branches remain untouched.
- The separately observed T13/T15/T16 branches carry adaptive, micro-challenge, and teacher-dashboard work. They were not cherry-picked or rewritten; their integration contracts and ownership remain with those tracks. T14 was not touched.
- Verification in this worktree: `npm run build` passed; `npm test` passed five browser viewports (small phone, phone, iPad portrait, iPad landscape, desktop); Flutter analyze passed; Flutter tests reported 16 passed and two live-API E2E tests skipped because their fixtures/API are absent; backend pytest reported 33 passed and 19 PostgreSQL integration tests skipped because `LUBNA_TEST_DATABASE_URL` is unset. Discovery cross-package validation passed; DA-02 and DA-03 validators each checked 512 synthetic plans; T12 and LL-02 through LL-05 pack validators passed. The LL-01 validator could not run because `sentencepiece` is unavailable in the isolated Python environment; the VI-01 image validator could not run because Pillow is unavailable. No dependencies were installed.
- Authenticated end-to-end verification requires the dedicated local PostgreSQL database described above and a fresh synthetic enrollment. The current environment has no PostgreSQL service, no listeners on the application/database ports, and no usable free space on the workspace volume. No shared database was contacted.
- Do not describe the journey as complete across all educational stations: Visual Intelligence stations VI-02 through VI-05 remain unfinished; T13 adaptation and T16 teacher decisions are pending; T14 is explicitly out of scope. Full Journey Preview exposes all five worlds and bypasses progression locks for review, but it does not make unfinished activities playable.
