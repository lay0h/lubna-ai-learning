# T07 — CV Model Training & Testing

## Current implementation target

T07 is a student-scoped training activity, not a separate standalone application. The implementation is stacked on the current T15 branch because that branch already contains the unmerged T01/T03/T13/T15 dependencies. T05 remains a separate candidate branch and is consumed by its immutable manifest contract; T06 remains independently owned.

- Backend: the existing FastAPI modular monolith, SQLAlchemy 2, Alembic and PostgreSQL.
- Authentication and scope: reuse T01's opaque session token and T03's authenticated membership boundary. Never accept a student or classroom identifier from the browser.
- Student experience: Flutter host plus the existing sandboxed React/TypeScript hybrid renderer and versioned ActivityAdapter MessagePort. Do not introduce a second frontend framework or a direct browser-to-model connection.
- ML: preserve the validated Colab prototype: frozen ImageNet MobileNetV2 feature extraction at 224×224 RGB, then StandardScaler + LogisticRegression (lbfgs, C=1.0, max_iter=1000, seed 42). The optional model-runtime packages are isolated in ai/computer-vision/requirements.txt; the normal API/test install does not need TensorFlow.
- Dataset: lubna-interest-collections/2.0.0-candidate, manifest SHA-256 fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e. The generated workspace must be mounted locally using LUBNA_CV_DATASET_ROOT; Google Drive is not required.

## T05 data contract and selection

The full generated manifests/dataset_manifest.csv is authoritative. The committed 80-record T05 catalog is a preview and must never be treated as the complete training inventory. T07 accepts only IDs present in the pinned manifest and assigned to train. Validation and test membership remain fixed and are never included in fitting.

The default T07 student run contract uses exactly 10 selected training images per class: 30 for Animals/Fruits and 40 for Sports Balls. The internal category evaluation runner uses a deterministic first-ten-per-class selection. The API validates the balanced default, one category per run, unique IDs, and at least two classes. It recalculates the validation and test fingerprints from the category rows and records them in every run.

T08 adds an explicit, opt-in `class_balance_experiment` mode on the graduation-aligned integration branch. It permits 1–20 distinct train images per class, at most 40 images total, and requires unequal class counts. This does not change the T07 default: clients that omit `selection_mode` continue to use balanced selection. The selected mode and per-class counts are persisted and revalidated by the training worker. Validation and test assets remain unavailable for training in both modes. See [T08 experiment modes](T08_DATA_QUALITY_MODEL_IMPROVEMENT.md).

T05 records source-declared license terms for every selected asset in `licensing_manifest.csv`; the per-asset rights status is `SOURCE_LICENSE_DECLARED` and classroom use is permitted subject to each source license's conditions. The top-level `classroom_release_ready=false` flag remains a separate application rollout gate. T07 validates the licensing manifest and does not override product deployment checks.

## Training evidence and integration

- Each run is owned by the authenticated membership_id and is also scoped by school_id and classroom_id.
- Run summaries identify the dataset/version/manifest, selected asset IDs and hash, validation/test split hashes, model configuration, metrics, status, duration, and errors. Artifacts are stored outside Git and outside the web root.
- Test metrics describe the model, not the learner. Never write model accuracy, confidence, image selection count, time spent, or training completion as T13 mastery evidence.
- Issue #7 names image_label_quality and model_prediction_interpretation. The T13 catalog currently has proposed skills t13-label-quality and t13-prediction-errors; these identifiers and independent assessment events must be agreed with T13/T15 before emission. A fresh authored challenge, not the model score, is the evidence source.
- T08 receives versioned run summaries and compares controlled changes using the same fixed validation/test asset identities. Improvement is measured, never promised.
- T14 camera participation is not required. The activity and its complete learning path must work with the camera off.

## Runtime and release boundaries

The Colab lifecycle checks establish cooperative cancellation at checkpoints; they do not prove interruption inside a TensorFlow prediction or sklearn fit call. The integrated worker must check cancellation and its runtime deadline between image batches, feature extraction, fitting and evaluation, and record interrupted jobs as cancelled/failed. A process restart must not leave a run permanently marked as running.

The initial runtime budget is configurable and defaults to 120 seconds for the worker. The process also caps active plus queued runs at two by default; overload is rejected with a retryable 429 response. Both are development safeguards, not team-approved service-level objectives. The deployment must configure LUBNA_CV_DATASET_ROOT and LUBNA_CV_MODEL_DIR to private local/mounted storage. No raw image archive, prepared image, model binary, Colab path, Drive link, token, or student data is committed.

## Verification status

The Colab handoff records 10/10 selection tests, 7/7 lifecycle tests, selection-impact verification, and Animals test accuracy 90.22% (macro F1 0.9009). The committed reproducible held-out report now evaluates Fruits and Sports Balls on their fixed test partitions: Fruits accuracy 63.56% (macro F1 0.6264), Sports Balls accuracy 79.17% (macro F1 0.7815). Their validation results are 65.78% (macro F1 0.6535) and 72.92% (macro F1 0.7292), respectively. These are experimental model results, not learner scores or proof of classroom readiness.


## Authenticated catalog API (integration groundwork)

The backend exposes `GET /v1/schools/{school_slug}/cv/catalog/{category_id}` through the existing authenticated student session boundary.

- The response is bounded to the first 20 training-record identifiers per class and states the required 10 selections per class.
- It returns asset IDs and sample numbers only. It does not return image bytes, source paths, manifest rows, validation records, or test records.
- The route requires an authenticated student membership and returns a generic unavailable response if the private T05 workspace cannot be validated.
- The catalog exposes `preview_available` only when `LUBNA_CV_INTERNAL_PREVIEW_ENABLED=true`; this is an internal development switch. Source-license eligibility is recorded per asset; full application rollout remains separately gated.
- The original T05 PR #25 was superseded by the graduation integration and closed. Source-license terms are documented and mapped per asset. Private deployment hosting and full application release checks remain open under Issue #5; keep `classroom_release_ready=false` until those product checks pass.

The catalog contract is covered by a PostgreSQL-backed API test that verifies authentication, expected class coverage, unique identifiers, train-only membership, and omission of filesystem/image fields. On the latest T07 validation run, backend tests and the migration-chain check passed; the hybrid type-check/build and preview/bridge checks also passed.

## Remaining acceptance work

1. The authenticated API training and persisted T08 comparison gate has passed. Complete a separate signed-in student UI smoke for the internal train-image preview and result display. The real API acceptance workflow deliberately leaves the internal preview flag disabled; enable it only in an isolated development environment for this UI check.
2. Confirm persistent deployment hosting and product release acceptance with T05/T18 before exposing the integrated feature to a live class. Source-license eligibility is already documented; do not treat it as a missing permission request.
3. Obtain T13 owner confirmation of the proposed `t13-label-quality` and `t13-prediction-errors` skill/rubric mapping. T15 remains the sole evidence producer; training metrics remain model metrics, not learner mastery.
4. Complete cross-track accessibility and camera-off parity checks.


## Student-side CV training bridge

The existing Flutter ApiAuth client now exposes a dedicated cvRequest method that uses the same authenticated session, school slug, transport, and error handling as the existing learning API. It does not create a second token store or let the React frame call the backend directly.

The existing ActivityAdapter MessagePort now carries typed T07 commands for:
- Loading the authenticated train-only sample catalog.
- Submitting exactly the selected training asset IDs to the existing CV run API.
- Polling a run, requesting cooperative cancellation, and retrieving the completed result.

The React panel is mounted in the existing Visual Intelligence world, but student access is disabled by default with `LUBNA_CV_STUDENT_ENABLED=false`. Flutter checks the authenticated `/cv/status` route before mounting it, and the catalog/run/progress/cancel/result routes enforce the same server-side gate. For isolated internal development only, the flag may be enabled against the private candidate workspace; this does not approve classroom use. Production/classroom configuration remains gated by the owning tracks' release decision.

When the panel is enabled, it supports category selection, ten train-only asset IDs per class, training progress/cancellation, held-out metrics, model/split identity, and prediction mistakes. It also has an authenticated internal preview flow: the panel requests one selected train asset through the existing MessagePort, Flutter's authenticated `cvRequest`, and the backend preview endpoint. The response contains bounded JPEG bytes encoded as base64; the panel verifies the asset ID, media type, size, and base64 format before rendering. The endpoint checks student authentication, school/classroom scope, train-only membership, the prepared image SHA-256, and `Cache-Control: no-store`. It is disabled unless `LUBNA_CV_INTERNAL_PREVIEW_ENABLED=true`.

For internal end-to-end testing, configure `LUBNA_CV_DATASET_ROOT` to the generated T05 workspace, `LUBNA_CV_STUDENT_ENABLED=true`, and `LUBNA_CV_INTERNAL_PREVIEW_ENABLED=true` in an isolated development environment. Keep `classroom_release_ready=false` and `approved_for_classroom_use=false`; do not expose this configuration as a classroom deployment. No local demo server or browser-to-filesystem path is used by the student app.

After results, the panel offers the existing T15 authored independent missions `t13-label-quality` and `t13-prediction-errors`. Only the student's server-graded T15 attempt enters the existing T15→T13 evidence adapter; model metrics, confidence, selection count, and training completion never become learner mastery evidence.


## Internal T05 image-preview endpoint

The current T07 branch implements `GET /v1/schools/{school_slug}/cv/assets/{asset_id}/preview` for internal development. This is separate from classroom release approval and remains disabled by default. It:
- uses the existing authenticated student session and school/classroom membership boundary;
- requires `LUBNA_CV_STUDENT_ENABLED=true`, `LUBNA_CV_INTERNAL_PREVIEW_ENABLED=true`, and a configured private `LUBNA_CV_DATASET_ROOT`;
- accepts only known `train` assets from the pinned T05 manifest;
- resolves the prepared image under the private dataset root and verifies the exact returned bytes against the manifest SHA-256;
- rejects oversized, non-JPEG, missing, modified, unknown, validation, and test assets with a generic unavailable response;
- returns bounded JPEG base64 through the existing authenticated JSON bridge with `Cache-Control: no-store`.

The API test covers unauthenticated and cross-school access, successful train-image bytes, validation/test rejection, tampered bytes, and the disabled preview flag. This provides a safe internal preview path for testing the existing student panel. It does not change T05's candidate status, grant image rights, approve classroom use, or authorize public hosting. The separate `datasets/t05/serve_demo.py` remains a local-only T05 library demonstration, not the student application's delivery mechanism.

## T07 → T08 run-summary contract v1

T08 can retrieve a completed, membership-scoped run summary from `GET /v1/schools/{school_slug}/cv/runs/{run_id}/result`. The response now identifies `summary_schema_version: "1.0.0"` and carries the run ID, model ID and model hash, T05 dataset/version/manifest identity, selected training asset IDs, validation/test split fingerprints, an explicit fixed-split evaluation protocol and metric list, model and preprocessing configuration, validation/test metrics, and held-out prediction records. Private artifact paths are removed before returning the summary.

T08 should compare two summaries only when their evaluation split fingerprints and evaluation configuration match. A change in selected training IDs or dataset provenance should be displayed as an explicit data change; an improvement must be measured, never promised. The run-summary schema is separate from T13 learning evidence: T07 does not emit mastery events.


## Reproducible Fruits and Sports Balls held-out evaluation

After the T05 V2 notebook has generated the full authoritative workspace, run the new evaluation runner in the same Colab runtime (or another authorized machine with that workspace mounted):

```bash
git clone --depth 1 --branch feature/t07-cv-model-training-integration https://github.com/lay0h/lubna-ai-learning.git /content/lubna-ai-learning
cd /content/lubna-ai-learning
pip install -r ai/computer-vision/requirements.txt
PYTHONPATH=backend python ai/computer-vision/evaluate_t07_categories.py \
  --dataset-root /content/lubna-interest-collections \
  --model-dir /content/lubna-t07-evaluation-models \
  --output /content/t07-held-out-evaluation.json
```

The runner deterministically selects the first ten checksum-verified train assets per class, validates the selection against the pinned T05 manifest, and evaluates the unchanged validation and held-out test partitions. It writes the selected asset IDs/hash, manifest identity, fixed split fingerprints, model/preprocessing configuration, per-class classification reports, accuracy, macro-F1 and confusion matrices. Model artifacts and reports stay outside the repository and dataset workspace. This runner is reproducible evaluation code; actual Fruits/Sports Balls metrics are not claimed until it has been executed against the generated T05 workspace.


## Real-data API acceptance automation

The dedicated T05 → T07 → T08 acceptance runner is
`ai/computer-vision/real_api_acceptance.py`. It uses a synthetic student
session against the integrated FastAPI application, creates distinct
authenticated V1/V2 runs from the pinned T05 candidate, submits the existing
T08 comparison endpoint, and verifies the corresponding PostgreSQL rows and
private classifier artifact checksums.

The runner is invoked by the `real-data-api-acceptance` job in
`.github/workflows/t05-t07-t08-real-acceptance.yml`. The workflow runs on
relevant pull requests and `main` pushes, and can also be started manually
with `workflow_dispatch`. It rebuilds the authoritative T05 workspace from
the notebook's pinned public source revisions. It keeps classroom approval
flags false and uploads only redacted evidence plus the small classifier
artifacts as private GitHub Actions artifacts with 30-day retention; raw image
archives and prepared images are not uploaded or committed.

**Latest acceptance: PASS** in [GitHub Actions run #48121924543](https://github.com/lay0h/lubna-ai-learning/actions/runs/48121924543):
- V1 run: `dca9ff4a-5783-4a60-bace-486b2fac5226`
- V2 run: `021f4d15-d5f6-4597-904f-0d4119bcab35`
- Persisted T08 comparison: `30c68287-b4f4-42cc-9e1d-c48a9267689f`
- PostgreSQL persistence and non-superuser cross-school RLS checks passed.
- Model artifacts match their recorded SHA-256 checksums.
- Student mastery was not emitted.

This is real authenticated API acceptance, not a substitute for the separate
signed-in student UI preview smoke, classroom rights approval, or production
storage configuration. Offline Colab reports remain supporting historical
evidence.
