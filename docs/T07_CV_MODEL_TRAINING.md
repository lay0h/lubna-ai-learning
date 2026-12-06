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

The current Colab experiment uses exactly 10 selected training images per class: 30 for Animals, 30 for Fruits and 40 for Sports Balls. The API validates this same experimental shape, one category per run, unique IDs, and at least two classes. It recalculates the validation and test fingerprints from the category rows and records them in every run.

T05 currently sets classroom_release_ready=false and approved_for_classroom_use=false. Internal technical experiments may read this candidate, but this status must be preserved in every run. T07 does not approve the assets, publish them, or make a classroom-release decision.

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

The Colab handoff records 10/10 selection tests, 7/7 lifecycle tests, selection-impact verification, and Animals test accuracy 90.22% (macro F1 0.9009). Fruits and Sports Balls have validation-only results (48.44% and 79.17% respectively); their held-out test evaluations are still required. The current run reports are experimental evidence, not proof of application integration or classroom readiness.


## Authenticated catalog API (integration groundwork)

The backend exposes `GET /v1/schools/{school_slug}/cv/catalog/{category_id}` through the existing authenticated student session boundary.

- The response is bounded to the first 20 training-record identifiers per class and states the required 10 selections per class.
- It returns asset IDs and sample numbers only. It does not return image bytes, source paths, manifest rows, validation records, or test records.
- The route requires an authenticated student membership and returns a generic unavailable response if the private T05 workspace cannot be validated.
- The catalog is integration groundwork for the future ActivityAdapter; it is not an image-delivery endpoint and does not constitute approval to expose candidate images in a classroom.
- T05 PR #25 remains a draft and explicitly leaves deployment hosting, classroom authorization, and release approval open. Therefore the student-facing image picker, training trigger, progress view, and prediction review must remain gated until the owning team approves the T05 release and provides the image-delivery contract.

The catalog contract is covered by a PostgreSQL-backed API test that verifies authentication, expected class coverage, unique identifiers, train-only membership, and omission of filesystem/image fields. On the latest T07 validation run, backend tests and the migration-chain check passed; the hybrid type-check/build and preview/bridge checks also passed.

## Remaining acceptance work

1. Obtain T05's explicit classroom-release approval and the supported image-delivery contract before enabling image selection in the student UI.
2. Implement the ActivityAdapter flow for sample selection, run progress, cancellation, and held-out prediction interpretation using the approved delivery contract and Flutter host bridge. Do not connect the browser directly to the model service.
3. Agree with T08 on a versioned run-summary contract and with T13/T15 on independent assessment events for `image_label_quality` and `model_prediction_interpretation`. Training metrics remain model metrics, not learner mastery.
4. Complete held-out test evaluation for Fruits and Sports Balls, then run the cross-track accessibility and camera-off parity checks.


## Student-side CV training bridge

The existing Flutter ApiAuth client now exposes a dedicated cvRequest method that uses the same authenticated session, school slug, transport, and error handling as the existing learning API. It does not create a second token store or let the React frame call the backend directly.

The existing ActivityAdapter MessagePort now carries typed T07 commands for:
- Loading the authenticated train-only sample catalog.
- Submitting exactly the selected training asset IDs to the existing CV run API.
- Polling a run, requesting cooperative cancellation, and retrieving the completed result.

The React panel is mounted in the existing Visual Intelligence world. It supports category selection, ten sample IDs per class, training status/progress, cancellation, held-out test accuracy and macro-F1, the model ID and fixed test-split fingerprint, and a short list of prediction mistakes. It explicitly labels model metrics as model metrics, not student mastery evidence. It emits no T13 mastery events.

**Current UI limitation:** the catalog API returns sample identifiers and sample numbers, not image bytes or image URLs. The panel therefore selects the exact train asset IDs but does not yet display image previews. Do not mistake this identifier selector for a completed visual image-review experience. The next integration step is a team-agreed authenticated image-delivery route that preserves T05's checksum and train-only boundaries; no local demo server or browser-to-filesystem path is used by the student app.


## T07 → T08 run-summary contract v1

T08 can retrieve a completed, membership-scoped run summary from `GET /v1/schools/{school_slug}/cv/runs/{run_id}/result`. The response now identifies `summary_schema_version: "1.0.0"` and carries the run ID, model ID and model hash, T05 dataset/version/manifest identity, selected training asset IDs, validation/test split fingerprints, an explicit fixed-split evaluation protocol and metric list, model and preprocessing configuration, validation/test metrics, and held-out prediction records. Private artifact paths are removed before returning the summary.

T08 should compare two summaries only when their evaluation split fingerprints and evaluation configuration match. A change in selected training IDs or dataset provenance should be displayed as an explicit data change; an improvement must be measured, never promised. The run-summary schema is separate from T13 learning evidence: T07 does not emit mastery events.
