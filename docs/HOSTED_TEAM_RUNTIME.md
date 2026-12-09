# Private hosted LABNA team runtime

Deploy the approved five-world student and teacher application from GitHub main to a single Render HTTPS web service. The private team mode uses the existing Supabase PostgreSQL database, Supabase private object storage and a server-side model API. The existing classroom demo configuration remains the default. Enable hosted team mode only for the approved synthetic reviewers and the dedicated `synthetic-render` school.

## Local recovery

The local walkthrough and its checkpoint remain available separately. Tag `recovery/local-private-serve-2026-12-09` records the verified local Tailscale source, including its account allowlist support. The local runner uses its existing ignored database config, synthetic accounts, dataset, Keras cache and tutor port. Local accounts, sessions, progress and model files stay in the local recovery environment. The hosted team uses newly provisioned synthetic accounts and writes its own progress and approvals. [Local team testing](TEAM_TESTING.md)

## Required allocations

- Use the existing `lubna-dev` Supabase project. The complete team build needs at least Render `1c-2g` (Standard, 1 CPU and 2 GB RAM) as the first plan to validate. Free and Starter provide 512 MB. On a one-CPU Windows probe with the full app imported, a single worker and TensorFlow and BLAS thread counts capped at one, balanced and unequal training took 30.0 and 16.2 seconds and the T08 comparison passed. The overall peak was 783 MiB resident and 1,122 MiB private commit. The startup script applies the same thread caps. Confirm a cold-cache Linux run with Supabase before scheduling the demo. [Render compute plans](https://render.com/docs/compute-plans)
- Set `LUBNA_T04_HOSTED_MODE=retrieval` to run the hosted tutor from the server-side authored corpus when a provider is unavailable. The tutor returns an authored explanation and source citation using direct retrieval and makes no model requests. Use `provider` only after a successful real provider smoke test.
- Select an approved OpenAI-compatible chat-completions endpoint and model. Create its API key in that provider's dashboard within the approved plan. The API key is a runtime secret. LABNA sends only curated candidate metadata and concepts inferred from the corpus. The provider receives no raw learner questions, names, account IDs, classroom records, camera data or assessment answers. LABNA returns the existing authored explanation and bounds the model to source selection or abstention. A provider failure uses direct corpus retrieval. [Source controls](../backend/app/services/tutor.py)
- For authorized adult synthetic testing, the GroqCloud Free configuration to validate uses `LUBNA_T04_HOSTED_URL=https://api.groq.com/openai/v1/chat/completions` and `LUBNA_T04_HOSTED_MODEL=qwen/qwen3.8-27b`. Create a dedicated project key in Groq Console and enter it as `LUBNA_T04_HOSTED_API_KEY` in Render. Verify provider data controls, current model availability and a source-selection smoke request before the demo. [API compatibility](https://console.groq.com/docs/openai) ? [Free limits](https://console.groq.com/docs/rate-limits) ? [Provider data controls](https://console.groq.com/docs/your-data)
- Confirm the approved T05 source revision and licenses for internal team use. The verified 3,320 prepared JPEGs and three manifests total 96.6 MB before model artifacts. Individual objects fit the published Supabase Free 50 MB file limit and the reviewed corpus fits within its listed 1 GB allowance, subject to storage already used in the project. Transfer the verified prepared workspace only. [Supabase storage limits](https://supabase.com/docs/guides/storage/uploads/file-limits) ? [Supabase pricing](https://supabase.com/pricing)

## Apply the school and database isolation

1. Verify the Supabase project, take a restorable LABNA backup, and check the current Alembic version. Review and apply the additive `0013_t18` revision from `0012_t18` using the existing TLS-verified migration and runtime connection settings locally. This adds policies for the two CV tables, bound to the existing restricted role, exact school and active student membership. Retain the existing school and classroom permissions. Render receives only the runtime DSN and never applies migrations. See [initial Render setup](RENDER_DEPLOYMENT.md).
2. Run the synthetic school provisioning in the initial Render guide using the target version `0013_t18` in the revision guard. Create `synthetic-render` only if absent. Store its randomized classroom code and test credentials in the existing ignored fixture file. Use a dedicated signing secret for the service and its enrollment code. The teacher decides each world transition. Mastery, recorded completion, awards and approval remain distinct.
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

## Configure Render on the integrated main commit

Create or update the one Python web service with the build and start commands in the [Render setup](RENDER_DEPLOYMENT.md). Select the approved compute allocation in the Render web service form, keep automatic deployment off during review, and use `/healthz` for the health check. The repository's Free blueprint is for the limited classroom demo. The hosted team flag must be set for both build and runtime. The build packages the pinned CV requirements, Arabic tokenizer, pinned MobileNetV2 backbone and server-side curriculum. The tutor knowledge stays in the repository's existing authored curriculum files and is read by the backend. Build files, secrets, datasets and generated classifiers stay out of Git.

| Setting | Value or source |
| --- | --- |
| `LUBNA_HOSTED_DEMO_SCHOOL_SLUG` | `synthetic-render` |
| `LUBNA_HOSTED_TEAM_TESTING` | `true` |
| `LUBNA_HOSTED_TEAM_ACCESS_PASSWORD` | Random password of at least 32 characters for the HTTPS team access prompt |
| `LUBNA_DATABASE_URL` | Existing restricted Supabase runtime DSN with hostname verification |
| `LUBNA_T01_SECRET_KEY` | Private signing secret used to provision the synthetic school |
| `LUBNA_CV_STORAGE_PROJECT_URL` | `https://<project-ref>.supabase.co` for the existing project |
| `LUBNA_CV_STORAGE_PUBLISHABLE_KEY` | Supabase publishable key |
| `LUBNA_CV_STORAGE_EMAIL` and `LUBNA_CV_STORAGE_PASSWORD` | Dedicated runtime Storage service login |
| `LUBNA_T04_HOSTED_MODE` | Set `retrieval` for provider-independent hosting. The default `provider` requires the three settings below. |
| `LUBNA_T04_HOSTED_URL` | In `provider` mode, the approved provider's HTTPS endpoint ending in `/chat/completions` |
| `LUBNA_T04_HOSTED_MODEL` and `LUBNA_T04_HOSTED_API_KEY` | In `provider` mode, the approved model and private API key |
| `supabase-lubna-dev.crt` | Render secret file with the official Supabase CA |

Open the exact Render HTTPS origin. The browser prompts for username `labna-team` and the configured access password before loading LABNA. Inside the app, sign in or enroll using the dedicated classroom credentials. Share those credentials only with authorized adult testers. Secure LABNA session cookies and server-side progression remain in force.

Hosted research access uses the approved synthetic curriculum, private candidate CV assets and the existing T15 question bank. The release build keeps camera and microphone use disabled through both application configuration and response policy. Keep T14 camera verification on the separate allowlisted adult research setup.

The reviewed notebook tutor has a separate, opt-in hosted research profile for a single authorized synthetic adult account. Its provider, content approvals, private mount and smoke checks are documented separately. [T04 reviewed hosted profile](T04_REVIEWED_RAG_INTEGRATION.md#hosted-adult-research-profile)

## Acceptance smoke checks

- Confirm `/healthz` is live, the HTTPS origin challenges unauthenticated requests and requests to other school slugs are denied.
- Sign in as the synthetic teacher and student through the same origin. Verify the five worlds and an actual pending approval before opening the next world.
- Verify a cold-cache protected CV asset, one balanced T07 run, one T08 comparison and the corresponding private model object. Reconnect to confirm persisted results are available after a service restart.
- Ask the tutor a reviewed question and verify a source citation and the expected response mode for the deployment. Check a normal adaptive challenge and confirm the teacher can view and approve it. Verify the release never offers camera access.
