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
