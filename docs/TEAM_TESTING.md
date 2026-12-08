# Five-world team testing

The integrated Flutter and React app runs at [http://127.0.0.1:8021/](http://127.0.0.1:8021/). Select the student or teacher role on the welcome screen. The synthetic `student` and `teacher` passwords and classroom code are in `.venv/runtime/team-testing-accounts.local.json`. Use the classroom code to start a fresh journey through registration. The original synthetic student retains the verification journey and rewards.

## Environment

- The app uses the existing T01 sessions, T03 curriculum, T13/T15 question bank, and T16 teacher dashboard in the dedicated `synthetic-team-testing` school. It binds to loopback and requires matching connections to the same `lubna_preview_team_*` database with separate owner and runtime roles.
- Migration `0012_t18` adds two CV policies for the dedicated database and school. Both CV tables still force RLS. Each CV run and comparison is visible only within its active learner membership. App startup checks the runtime role and both policies.
- The four transitions use the existing teacher decision ledger. A completed world earns its collectible and creates one pending request. The educator approves the request for the individual learner. The progression state and collectibles persist across sessions.
- The lab uses the pinned T05 candidate manifest. T07 uses the existing frozen MobileNetV2 features and classifier. T08 compares against the same validation and test partitions. The learner goes from VI-01 to VI-03, VI-04, then the Vision Explorer Mission. VI-02 remains reserved for its future content.
- The tutor retrieves Arabic explanations from the existing educator-review corpus. The running preview uses the loopback model to select a source. It falls back to direct retrieval when the model is unavailable. The assessment bank stays server-side. Adaptive challenges use the local T15 bank and report evidence through the existing T13/T16 contracts.
- Camera access defaults to off. `--adult-research` enables opt-in for the seeded `adult-research` account only. The server checks its account ID and username. MediaPipe runs in the browser, and camera frames and landmarks stay in memory. Share the adult credentials only with authorized adult research participants.

## Reproduce the environment

1. In the existing local PostgreSQL instance, create an empty database with a name starting with `lubna_preview_team_`. Use a migration owner and a separate login with no elevated privileges, role memberships, or application object ownership. Store the two connection URLs and a new random signing key in the ignored `.venv/runtime/team-testing-db.local.json` with keys `owner`, `runtime`, and `key`. The configuration validator rejects remote hosts and connection URL options.
2. Use the backend lockfile and `ai/computer-vision/requirements.txt` in a Python 3.13 environment. Prepare the authorized T05 candidate workspace and the pinned local MediaPipe runtime for adult testing. Run `flutter pub get` in `apps/student` and `npm ci` in `apps/student/hybrid` for a fresh checkout.
3. From the repository root, prepare the build. The last command uses the local staging paths from this workstation. Use your matching reviewed artifacts if those paths differ.

```powershell
Push-Location apps/student/hybrid
npm.cmd run build
Pop-Location
Push-Location apps/student
flutter build web --debug --no-pub --no-web-resources-cdn --output build/team-testing --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic-team-testing --dart-define=LABNA_T14_RESEARCH_CAMERA=true
Pop-Location
node ai/engagement/stage-research-runtime.mjs .venv/runtime/t14-artifacts/node_modules/@mediapipe/tasks-vision .venv/runtime/t14-artifacts/face_landmarker.task team-testing
```

4. From the repository root, migrate and seed the dedicated local database once. Use the Python executable from the installed CV environment. Keep the credential file inside the ignored runtime directory.

```powershell
$teamSettings = Get-Content -LiteralPath .venv/runtime/team-testing-db.local.json -Raw | ConvertFrom-Json
$env:LUBNA_DATABASE_URL = $teamSettings.runtime
$env:LUBNA_MIGRATION_DATABASE_URL = $teamSettings.owner
$env:LUBNA_T01_SECRET_KEY = $teamSettings.key
$env:LUBNA_TEAM_TESTING = 'true'
$env:LUBNA_FULL_JOURNEY_PREVIEW = 'false'
$teamPython = (Resolve-Path .venv/runtime/vision-model-env/Scripts/python.exe).Path
Push-Location backend
& $teamPython -B -c 'from app.config import Settings; Settings().validate_team_testing_database()'
if ($LASTEXITCODE -ne 0) { throw 'Invalid team database target' }
& $teamPython -B -m alembic upgrade 0012_t18
if ($LASTEXITCODE -ne 0) { throw 'Team database migration failed' }
& $teamPython -B -m scripts.grant_local_vision_preview_runtime
if ($LASTEXITCODE -ne 0) { throw 'Team runtime grants failed' }
& $teamPython -B -m scripts.seed_team_testing
Pop-Location
```

5. From the repository root, launch one process for the API and the Flutter build. The local dataset path file points to the verified candidate. Set `KERAS_HOME` to the local model cache to reuse the reviewed backbone weights. Add `--adult-research` only for authorized adult testing. Add `--tutor-model-port 18044` when the reviewed source selector is running on that local port. The runner keeps classifier artifacts in a private OS temporary directory by default.

```powershell
$teamPython = (Resolve-Path .venv/runtime/vision-model-env/Scripts/python.exe).Path
$teamDataset = (Get-Content -LiteralPath .venv/runtime/t05-replay/verified-cached-workspace.local.txt -Raw).Trim()
$env:KERAS_HOME = (Resolve-Path .venv/runtime/vision-keras).Path
Push-Location backend
& $teamPython -B -m scripts.run_team_testing --dataset $teamDataset
Pop-Location
```

## Verification and deployment readiness

One signed-in synthetic learner completed all 22 playable stations through FastAPI. Each transition first returned `TEACHER_APPROVAL_REQUIRED`. Approval opened the next world for that learner and left a second learner's world locked. Repeating the decision kept one approval. After signing in again, the learner retained all four decisions, five world collectibles, the explorer wristband, and the selected avatar accessory.

1. Discovery → Visual Intelligence. The iPad browser also verified the pending Arabic label, the teacher's dashboard decision, and the student's live unlock.
2. Visual Intelligence → Language Lab. Real balanced and unequal model runs selected 30 and 24 training images and returned 93.8% and 80.0% test accuracy for this experiment. Both runs shared the fixed evaluation partitions. The independent mission completed through the ordinary lesson API.
3. Language Lab → AI Detective. All five language stations saved their results and the opening question returned in the final station.
4. AI Detective → Prompt Lab. The student completed all 18 cases and opened the secret message. All 14 Prompt Lab challenges and the final journey message followed approval.

The iPad browser covered the grounded tutor, a signed-in student challenge, saved feedback, resume, and the estimate on the teacher dashboard. UTF-8 Arabic tutor probes demonstrated local source selection and direct retrieval through the same corpus. The phone-sized Edge test used a simulated camera stream with real local MediaPipe and covered opt-in, lesson start, support, cooldown, and permission revocation. Physical-device camera and native client verification remain pending.

The final checks passed 299 backend tests on disposable PostgreSQL, 23 Flutter tests, the separately enabled live T01 Flutter test, all five hybrid browser viewports, and 28 T14 policy cases. Flutter analysis and both frontend builds passed. The T05 workspace's 3,320 image hashes and partition counts matched the pinned manifest. The legacy standalone learning test remained opt-in while the integrated journey was tested through the live application.

Before any shared deployment, review curriculum and dataset release approvals, the educator-review tutor corpus, `0012_t18` with the existing migration chain, and HTTPS and restricted roles in the target environment. Team testing stays loopback-only. Production classroom access retains the established teacher gates. Cloud configuration, databases, and deployment are outside this local review.
