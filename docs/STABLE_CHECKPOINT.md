# LABNA Full Journey checkpoint

This checkpoint preserves the integrated Flutter and React journey and the FastAPI and PostgreSQL services at Alembic revision `0009_t07_t08`. The walkthrough uses synthetic accounts in a local PostgreSQL instance.

## Status

| Area | Working in this checkpoint | Release follow-up |
| --- | --- | --- |
| Student access | Enrollment code registration, sign-in, session recovery, avatar colors and accessories, interests, and profile restoration. | Deployment configuration and educator approval remain separate from the local verification. |
| Five worlds | Direct entry, one introduction per unit, classroom-scoped attempts, feedback, checkpoints, and resume across Discovery, Visual Intelligence, Language Lab, AI Detective, and Prompt Lab. Achievements and the six collectibles reflect saved station completions. | VI-02 is reserved. Draft content and assessment coverage still need educator review. |
| Visual Intelligence | VI-01 has the integrated experiments. The synthetic preview supports T07 training, T08 comparison, and the Vision Explorer Mission. The model runs on selected images and fixed evaluation partitions. | The private T05 candidate must be prepared outside Git, with its pinned manifest. The candidate and later vision stations are gated to synthetic preview. |
| Teacher | Sign-in, authorized classroom switching, roster and per-learner summaries, difficulty bounds, lesson assignments, approval and rejection, and decision history. | Classroom creation and enrollment-code provisioning are administrative operations. Student-facing assignment delivery and the consumer of teacher progression decisions are pending. |
| Adaptive learning | T03 activity evidence, stable skill metadata, the recommendation interface, and T16 persistence for bounds and decisions. | The T13 provider and adaptive recommendations are maintained separately at [T13 `cddf2e8`](https://github.com/lay0h/lubna-ai-learning/tree/cddf2e8092797b039e26dbe42fc230cff728f177). Wiring recommendations and approval-driven learner transitions into this journey is pending. |
| Camera engagement | The journey works with camera input disabled. The integrated T07/T08 CV flow uses dataset images. | [T14 `e6166e1`](https://github.com/lay0h/lubna-ai-learning/tree/e6166e1ffe0ea0cc98daff1a6a47beb1e6e3165e) remains a separate prototype. Learner camera enablement, validation, and the support-signal contract are pending. |
| RAG tutor | **اسأل لبنة** in the synthetic preview retrieves allowlisted Arabic teaching explanations and abstains or offers a safe fallback. A local model can rank the retrieved sources. | The corpus remains an educator-review draft. Broader content approval, production model review, and voice integration are pending. |

The normal classroom mode connects both roles to the same school and classroom. Full Journey Preview accepts only synthetic student sessions and keeps its progress separate from regular classroom reports. [Teacher dashboard](T16_TEACHER_DASHBOARD.md) · [Vision and teacher preview](VISION_AND_TEACHER_PREVIEW.md) · [T13 handoff](T03_T13_HANDOFF.md)

## Set up a fresh local checkout

Use Python 3.13, uv, Node.js 24, Flutter 3.50.1 or later with Dart 3.14, and a local PostgreSQL instance. The commands below use PowerShell.

1. In `psql` connected to your local instance with an administrator account, create a dedicated development database with separate migration and runtime roles. The `\password` commands prompt interactively.

   ```sql
   CREATE ROLE lubna_checkpoint_owner LOGIN BYPASSRLS;
   CREATE ROLE lubna_checkpoint_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
   \password lubna_checkpoint_owner
   \password lubna_checkpoint_runtime
   CREATE DATABASE lubna_preview_checkpoint OWNER lubna_checkpoint_owner;
   ```

2. In a fresh checkout, copy `.env.example` to the ignored root `.env`. Set `LUBNA_DATABASE_URL` to the runtime connection and `LUBNA_MIGRATION_DATABASE_URL` to the owner connection. Both use `127.0.0.1`, the same port and database, and their respective role. Set `LUBNA_T01_SECRET_KEY` to a fresh random secret of at least 32 bytes. Keep an existing workspace's private configuration intact by using a separate checkout for the fresh setup.

3. Install the backend and pinned Arabic tokenizer, migrate the dedicated database, apply restricted runtime grants, and provision the two synthetic schools.

   ```powershell
   Set-Location backend
   uv sync --locked --python 3.13
   uv pip install --python .venv/Scripts/python.exe sentencepiece==0.2.1
   uv run --no-sync alembic upgrade head
   uv run --no-sync python -m scripts.grant_local_vision_preview_runtime
   uv run --no-sync python -m scripts.seed_local_checkpoint journey
   uv run --no-sync python -m scripts.seed_local_checkpoint classroom
   ```

   The seed commands write ignored credential files under `.venv/runtime/`. Sign in as `student` in either mode, or use the classroom enrollment code to register another learner. Sign in as `teacher` in classroom mode. That classroom includes one synthetic pending approval for review.

4. From the repository root, build the hybrid bundle and both Flutter builds.

   ```powershell
   Set-Location apps/student
   npm.cmd --prefix hybrid ci
   npm.cmd --prefix hybrid run build
   flutter pub get
   flutter build web --debug --no-web-resources-cdn --output build/vi-journey-preview --dart-define=LABNA_FULL_JOURNEY_PREVIEW=true --dart-define=T01_SCHOOL_SLUG=synthetic-preview
   flutter build web --debug --no-web-resources-cdn --output build/t16-classroom-review --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic-teacher
   Copy-Item -LiteralPath hybrid/device-frame.html -Destination build/vi-journey-preview/device-frame.html
   ```

## Launch the two modes

Open each terminal from the repository root. Both backends can use the same dedicated local database and the two synthetic schools created above.

### Full five-world student preview

```powershell
Set-Location backend
$env:LUBNA_FULL_JOURNEY_PREVIEW='true'
$env:LUBNA_VISION_STUDENT_FLOW='true'
$env:LUBNA_VISION_MISSION_PREVIEW='true'
$env:LUBNA_T04_TUTOR_PREVIEW='true'
$env:LUBNA_FLUTTER_WEB_DIR=(Resolve-Path '../apps/student/build/vi-journey-preview').Path
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8007 --no-access-log
```

Open [Student preview](http://127.0.0.1:8007/) or [iPad frame](http://127.0.0.1:8007/device-frame.html).

For T07 and T08, reconstruct the candidate with the [pinned T05 notebook](https://github.com/lay0h/lubna-ai-learning/blob/fe02c6f/datasets/t05/T05_Dataset_Library_V2_Validated.ipynb) or use an approved local copy. Its manifest must match SHA-256 `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`. In that terminal, before starting Uvicorn, install and configure the optional model runtime.

```powershell
uv pip install --python .venv/Scripts/python.exe -r ../ai/computer-vision/requirements.txt
$env:LUBNA_CV_STUDENT_ENABLED='true'
$env:LUBNA_CV_INTERNAL_PREVIEW_ENABLED='true'
$env:LUBNA_CV_DATASET_ROOT=(Resolve-Path '<local-candidate-directory>').Path
$env:LUBNA_CV_MODEL_DIR=Join-Path $env:TEMP 'labna-checkpoint-models'
```

The first run loads official MobileNetV2 weights into the local Keras cache. Keep the source images, prepared candidate workspace, weights, and model artifacts outside Git. The tutor's default retrieval works without model downloads. To enable optional reranking, set `LUBNA_T04_LOCAL_MODEL_PORT` to the port of a compatible OpenAI-style local server on loopback.

### Shared classroom student and teacher review

```powershell
Set-Location backend
$env:LUBNA_FULL_JOURNEY_PREVIEW='false'
$env:LUBNA_VISION_MISSION_PREVIEW='false'
$env:LUBNA_CV_STUDENT_ENABLED='false'
$env:LUBNA_CV_INTERNAL_PREVIEW_ENABLED='false'
$env:LUBNA_T04_TUTOR_PREVIEW='false'
$env:LUBNA_ALLOW_LOOPBACK_HTTP_COOKIE='true'
$env:LUBNA_DISCOVERY_STUDENT_FLOW='true'
$env:LUBNA_VISION_STUDENT_FLOW='true'
$env:LUBNA_LANGUAGE_STUDENT_FLOW='true'
$env:LUBNA_DETECTIVE_V2_STUDENT_FLOW='true'
$env:LUBNA_PROMPT_LAB_V2_STUDENT_FLOW='true'
$env:LUBNA_FLUTTER_WEB_DIR=(Resolve-Path '../apps/student/build/t16-classroom-review').Path
uv run --no-sync uvicorn app.main:app --host 127.0.0.1 --port 8008 --no-access-log
```

Open [Classroom review](http://127.0.0.1:8008/) in separate browser profiles for student and teacher. Enroll the student in the seeded classroom or sign in to its seeded student account. Complete a lesson, open the teacher dashboard for that classroom, and refresh its roster. Review the pending request and record a decision. Reload both sessions to confirm the student's progress and the teacher's decision history.

## Verification

- Backend tests run from `backend` with `uv run --no-sync pytest -q`. Set `LUBNA_TEST_DATABASE_URL` to an empty disposable loopback PostgreSQL database named `lubna_test_*` and keep `LUBNA_DATABASE_URL` set to the separate local runtime role. Test fixtures upgrade and downgrade the disposable database. The classroom checkpoint test records actual student attempts, checks the teacher rollup and decision, and verifies both after reauthentication.
- From `apps/student`, run `flutter analyze` and `flutter test`. The two opt-in live Flutter tests use separate fixture configuration. From `apps/student/hybrid`, run `npm.cmd test` with Edge installed for browser layout coverage.
- Checkpoint verification passed 96 backend tests, including the shared student-to-teacher classroom scenario, and 22 Flutter tests. Flutter analysis and the five hybrid browser layouts passed.
- A fresh disposable PostgreSQL setup verified migration `0009_t07_t08`, both synthetic seed commands, signup through the restricted runtime role, teacher roster access, and a persisted approval decision. Browser checks verified all five teacher sections on desktop and phone and classroom switching.
- The student preview was exercised with the original T05 candidate and real model worker. The browser checks covered T07 training, T08 comparison, Vision Mission completion, achievements, and resume on phone and iPad-sized viewports. Physical iOS verification is pending.

## Recover the version

Fetch `checkpoint/full-journey-stable` or the annotated tag `recovery/full-journey-stable-2026-12-08`. The tag pins source, assets, migrations, and documentation. Existing database records and local credentials require their own restricted backups.
