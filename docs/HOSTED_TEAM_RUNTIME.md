# Private hosted LABNA team runtime

The `release/demo-ready` branch packages all five worlds and 22 stations in one Render Web Service. Flutter, the React lesson experience, and FastAPI share the same HTTPS origin. Access uses the team HTTP authentication prompt and an individual LABNA account in the existing `synthetic-render` school.

## Local recovery

The local walkthrough and its checkpoint remain available separately. Tag `recovery/local-private-serve-2026-12-09` records the verified local Tailscale source, including its account allowlist support. The local runner uses its existing ignored database config, synthetic accounts, dataset, Keras cache and tutor port. Local accounts, sessions, progress and model files stay in the local recovery environment. The hosted team uses newly provisioned synthetic accounts and writes its own progress and approvals. [Local team testing](TEAM_TESTING.md)

## Required allocations

- Use the existing `lubna-dev` Supabase project. The complete team build needs at least Render `1c-2g` (Standard, 1 CPU and 2 GB RAM) as the first plan to validate. Free and Starter provide 512 MB. On a one-CPU Windows probe with the full app imported, a single worker and TensorFlow and BLAS thread counts capped at one, balanced and unequal training took 30.0 and 16.2 seconds and the T08 comparison passed. The overall peak was 783 MiB resident and 1,122 MiB private commit. The startup script applies the same thread caps. Confirm a cold-cache Linux run with Supabase before scheduling the demo. [Render compute plans](https://render.com/docs/compute-plans)
- The initial demo profile sets `LUBNA_T04_HOSTED_MODE=disabled` and `LUBNA_T14_HOSTED_CAMERA=false`. The tutor route and camera runtime stay inactive while approvals are pending. The reviewed profile requires deliberate activation with its own settings. An inference error in reviewed mode returns tutor unavailability. [Reviewed RAG configuration](T04_REVIEWED_RAG_INTEGRATION.md#hosted-adult-research-profile)
- The separate `retrieval` and `provider` research modes use an authored draft subset. Keep both disabled in the initial demo. [Source controls](../backend/app/services/tutor.py)
- Confirm the approved T05 source revision and licenses for internal team use. The verified 3,320 prepared JPEGs and three manifests total 96.6 MB before model artifacts. Individual objects fit the published Supabase Free 50 MB file limit and the reviewed corpus fits within its listed 1 GB allowance, subject to storage already used in the project. Transfer the verified prepared workspace only. [Supabase storage limits](https://supabase.com/docs/guides/storage/uploads/file-limits) ? [Supabase pricing](https://supabase.com/pricing)

## Apply the school and database isolation

1. Verify that the existing database is still at Alembic revision `0013_t18`. The read-only release audit confirmed that revision and forced RLS on all 18 LABNA tables. The release adds no Alembic migration. Render uses the restricted runtime DSN. See [initial Render setup](RENDER_DEPLOYMENT.md).
2. Reuse the existing `synthetic-render` school, accounts and signing secret so enrollment and progress stay intact. Use the school provisioning procedure only if the isolated school is absent. Teacher decisions continue to control world transitions.
3. Keep the target connection on `sslmode=verify-full` and supply the official Supabase CA through a Render secret file. Preserve the migration-owner password and URL in the private operator environment.

## Stage private CV storage

1. In Supabase Storage, create the **private** bucket `labna-team-cv`, with a maximum object size of 50 MB and MIME types `image/jpeg`, `application/json`, `text/csv`, and `application/octet-stream`. Use the dashboard to create two confirmed service identities under Supabase Authentication. One is the Render runtime reader and model writer and one is the staging operator. Give both distinct random credentials. Keep operator credentials out of Render. The LABNA student and teacher accounts are separate. [Private buckets](https://supabase.com/docs/guides/storage/buckets/fundamentals)
2. With a Supabase administrator authorized to define Storage policies connected to the approved project, run the following against the private bucket. Supply exact Supabase Auth user UUIDs using the operator shell variables. For the DSN use your local, TLS-verified psql login configuration. The script adds only bucket-scoped policies. Restrictive guards protect the bucket from unrelated users and limit the dedicated service identities to this bucket, even when other project policies are permissive. The runtime can read the reviewed dataset and create a model object, while the staging identity can also upload the dataset.

    ```powershell
    psql -X -v "runtime_uid=$runtimeUserId" -v "operator_uid=$stagingUserId" -f backend/scripts/configure_hosted_cv_storage.sql
    ```

3. From `backend/`, validate the reviewed T05 workspace first. Use the licensing-reviewed V2 workspace rather than a previous local-only cached edition if the older manifest is marked `REVIEW_REQUIRED`. The uploader checks sizes, signatures and pinned digests before upload. It sends the prepared JPEGs and manifests to a private versioned prefix. It verifies existing immutable objects if you rerun a partial transfer.

    ```powershell
    uv run --locked python -m scripts.stage_cv_storage $preparedT05
    uv run --locked python -m scripts.stage_cv_storage $preparedT05 --upload
    ```

    For upload, set `LUBNA_CV_STORAGE_PROJECT_URL`, `LUBNA_CV_STORAGE_PUBLISHABLE_KEY`, `LUBNA_CV_STORAGE_BUCKET=labna-team-cv`, and the private `LUBNA_CV_STORAGE_OPERATOR_EMAIL` and `LUBNA_CV_STORAGE_OPERATOR_PASSWORD` in the operator process. The publishable key alone provides no access to the bucket. The stage command can also copy selected reviewed synthetic classifier files. Use `--model-root` with the private local model directory and repeat `--model-run` with each authorized `RUN_UUID:SHA256` from your local verification. It verifies and copies the bytes without deserializing them. Copying a model does not transfer local run records or classroom data.

The hosted worker confirms that the exact bucket is private, fetches reviewed parts into a private transient cache and checks prepared JPEG hashes prior to use. A new CV run finalizes its database result only after the model artifact is written and verified in private storage. New model paths are content-addressed by run UUID and digest. Candidate assets are served only through the scoped existing CV endpoints. The API does not publish Storage URLs or path references. Local CV continues to read its existing workspace. [Dataset license scope](T05_LICENSE_COMPLIANCE.md)

## Configure the existing approved Render service

1. In the Render dashboard, identify the existing service approved for this demo and confirm its plan. Leave the active team service alone. Use [the blueprint](../render.yaml) as a reference. Applying it as a new resource can provision a paid service named `labna-demo-release`.
2. Once that service and any cost are approved, configure the repository and branch below with auto deployment off. Use the repository root and the Python runtime.

| Render field | Value |
| --- | --- |
| Branch | `release/demo-ready` |
| Instance | `1c-2g` |
| Build command | `bash backend/scripts/render-build.sh` |
| Start command | `bash backend/scripts/render-start.sh` |
| Health check | `/healthz` |
| Auto deploy | Off |

| Setting | Value or source |
| --- | --- |
| `PYTHON_VERSION`, `NODE_VERSION` | `3.13.18`, `24.22.0` |
| `LUBNA_HOSTED_DEMO_SCHOOL_SLUG` | `synthetic-render` |
| `LUBNA_HOSTED_TEAM_TESTING` | `true` |
| `LUBNA_HOSTED_DEMO_ORIGIN` | Omit to use the exact Render external URL. For an approved custom domain, set its exact HTTPS origin without a trailing slash. |
| `LUBNA_HOSTED_TEAM_ACCESS_PASSWORD` | At least 32 random printable characters. Retrieve the existing hosted-demo password or generate one for the separately approved service. |
| `LUBNA_DATABASE_URL` | Existing restricted Supabase runtime DSN. Keep `sslmode=verify-full` and use `sslrootcert=/etc/secrets/supabase-lubna-dev.crt`. |
| `LUBNA_T01_SECRET_KEY` | Existing hosted-demo signing secret that was used to provision the synthetic school |
| `LUBNA_CV_STORAGE_PROJECT_URL` | Existing Supabase project HTTPS origin from the ignored `render-team-public.local.env` |
| `LUBNA_CV_STORAGE_BUCKET` | `labna-team-cv` |
| `LUBNA_CV_STORAGE_PUBLISHABLE_KEY` | Supabase publishable key |
| `LUBNA_CV_STORAGE_EMAIL` and `LUBNA_CV_STORAGE_PASSWORD` | Dedicated runtime Storage service login |
| `LUBNA_T15_PROVIDER` | `bank` |
| `LUBNA_T04_HOSTED_MODE` | `disabled` for the initial deploy |
| `LUBNA_T14_HOSTED_CAMERA` | `false` for the initial build and runtime |
| `supabase-lubna-dev.crt` | Render secret file using the local official Supabase CA |

3. Enter the initial values under **Environment** and upload the CA under **Secret Files**. The existing ignored Windows helper `.venv/runtime/copy-hosted-render-setting.local.ps1` can copy the restricted DSN, CV credentials, and CA directly to the clipboard using `-Name` for the matching field. It can copy the hosted signing and access secrets when its private hosted configuration file is present. Retrieve those secrets from the authorized operator if the file is missing. The root `.env` can contain a different signing secret. **Save only** stages values for the next deploy. The start script supplies asset paths and receives `PORT` from Render. [Render environment settings](https://render.com/docs/configure-environment-variables)
4. With approval, manually deploy the exact release commit and run the camera-off, tutor-off checks below. Render receives the restricted runtime DSN. The migration-owner configuration and local test settings stay in their operator environments.
5. Enable reviewed RAG or adult camera only after their separate approvals and only on this demo service. For rollback to tutor-off, set `LUBNA_T04_HOSTED_MODE=disabled` and remove all `LUBNA_T04_REVIEWED_RAG_*` settings.

### Optional settings after authorization

| Setting | Value or source |
| --- | --- |
| `LUBNA_T04_HOSTED_MODE`, `LUBNA_T04_REVIEWED_RAG_PROVIDER` | Change to `reviewed`, `openai` after OpenAI and corpus approval |
| `LUBNA_T04_REVIEWED_RAG_STUDENT_ID` | Exact LABNA student UUID for the synthetic `adult-research` account in `synthetic-render` |
| `LUBNA_T04_REVIEWED_RAG_EXTERNAL_AUTHORIZED` | Set `true` after approving the reviewed content transfer, model access, and retention terms |
| `LUBNA_T04_REVIEWED_RAG_HOSTED_CORPUS_SHA256` | Approved corpus digest from the [T04 runbook](T04_REVIEWED_RAG_INTEGRATION.md#hosted-adult-research-profile) |
| `LUBNA_T04_REVIEWED_RAG_HOSTED_QUESTIONS` | JSON array containing the exact approved synthetic questions and follow-ups |
| `LUBNA_T04_REVIEWED_RAG_OPENAI_KEY` | Enter the approved project's key directly in Render's service **Environment** |
| `LUBNA_T04_REVIEWED_RAG_STORAGE_EMAIL`, `LUBNA_T04_REVIEWED_RAG_STORAGE_PASSWORD` | Dedicated read-only Supabase Auth identity for private `labna-team-t04` |
| `LUBNA_T14_HOSTED_CAMERA` | Change to `true` for build and runtime only for the approved adult research test |
| `LUBNA_T14_HOSTED_ADULT_RESEARCH_STUDENT_ID` | Exact LABNA `adult-research` UUID when enabling the camera |

Open the exact Render HTTPS origin. The browser prompts for username `labna-team` and the configured access password before loading LABNA. Inside the app, sign in or enroll using the dedicated classroom credentials. Share those credentials only with authorized adult testers. Secure LABNA session cookies and server-side progression remain in force.

With adult camera research enabled, the build stages pinned MediaPipe files privately. The authenticated app serves them only to the exact synthetic adult account. The browser asks for consent and activation starts after a lesson begins. `Permissions-Policy` permits only the approved top-level HTTPS origin, and microphone access stays disabled. Students keep the camera-off support overlay and activities.

The reviewed notebook tutor uses a single authorized synthetic adult account. Its OpenAI settings, content approvals, private storage options and smoke checks are in the T04 runbook. [T04 reviewed hosted profile](T04_REVIEWED_RAG_INTEGRATION.md#hosted-adult-research-profile)

## Acceptance smoke checks

- Confirm `/healthz` is live, the HTTPS origin challenges unauthenticated requests and requests to other school slugs are denied.
- Sign in as the synthetic teacher and student through the same origin. Verify the five worlds and an actual pending approval before opening the next world.
- Verify a cold-cache protected CV asset, one balanced T07 run, one T08 comparison and the corresponding private model object. Reconnect to confirm persisted results are available after a service restart.
- Ask two approved questions as the synthetic adult and verify `mode=rag`, five sources, and a contextual follow-up. Check safe provider failure, normal account denial, and independent assessment blocking.
- Complete a regular station, open LABNA's optional short challenge, and verify that teacher bounds and world locks apply. Reopen the course and verify the saved result and the teacher's evidence view.
- Verify camera-off behavior with a normal test student. If research support is enabled, test consent, denial, revocation, and lesson exit as the authorized adult from the exact Render origin on a physical device.

## Reproduce the local browser check

Use a disposable cluster listening on `127.0.0.1:55472` and a new `lubna_preview_team_release_smoke` database. Set `LUBNA_DATABASE_URL` to its restricted runtime login and `LUBNA_MIGRATION_DATABASE_URL` to its separate owner. Set `LUBNA_TEAM_TESTING=true` and generate a private signing secret for `LUBNA_T01_SECRET_KEY`. From `backend/`, run `python -m alembic upgrade head`, `python scripts/grant_local_vision_preview_runtime.py`, and `python scripts/seed_team_testing.py`. Store the matching `runtime`, `owner`, and `key` values in the ignored `.venv/runtime/team-testing-db.local.json` file at the repo root.

1. Run `npm run build` in `apps/student/hybrid`. In `apps/student`, run `flutter pub get` and build with `flutter build web --debug --no-web-resources-cdn --output=build/team-testing --dart-define=T03_HYBRID=true --dart-define=T01_SCHOOL_SLUG=synthetic-team-testing --dart-define=LABNA_T14_RESEARCH_CAMERA=true`.
2. From the repo root, run `node ai/engagement/stage-research-runtime.mjs <tasks-vision-package-dir> <face-landmarker-task-file> team-testing`. Use Tasks Vision 0.10.21 and its SHA-verified Face Landmarker file.
3. From the repo root with `PYTHONPATH` pointing to `backend`, run the command below. The fixture overrides OpenAI HTTP in-process with synthetic replies. It binds to loopback port 8032 and accepts only the release test database.

   ```text
   python backend/tests/demo_release_browser_server.py --runtime-dir .venv/runtime --web-dir apps/student/build/team-testing --dataset <reviewed-t05-directory> --rag-dir <verified-private-t04-directory>
   ```

4. From `apps/student/hybrid`, set `LABNA_DEMO_RELEASE_SMOKE=true`, `LABNA_ASSESSMENT_TEST_URL=http://127.0.0.1:8032/`, and `LABNA_ASSESSMENT_FIXTURE` to the absolute path to the ignored `team-testing-accounts.local.json` file. Run `node assessment-browser-test.mjs` with Edge installed. Start the adult test account with no ongoing lesson or independent challenge. The test uses a synthetic camera stream and real pinned MediaPipe.

The release checks passed 405 backend tests on disposable PostgreSQL, 23 Flutter tests with two opt-in tests skipped, and 10 T14 JavaScript tests. The integrated Edge check passed mocked generative RAG and follow-ups, authorized MediaPipe activation, lesson-linked recommendations, saved challenge resume, and a teacher-approved world unlock. A separate Edge HTTPS-origin fixture covered browser camera denial and revocation. The Render Linux cold start, actual provider calls from Render, and physical camera checks still require an authorized deployment.
