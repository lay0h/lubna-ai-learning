# T07 — CV Model Training & Testing

## Official scope (Issue #7)

T07 must let student-selected images affect a real classifier, show predictions and held-out evaluation, and identify the model and test split. The vertical slice includes:
- Frontend: sample selection, training progress, and results.
- Backend/data: run metadata, split identifiers, metrics, cancellation, and errors.
- ML: a small model or transfer-learning prototype and verified split isolation.
- Tests: student-selected input, split leakage, failure/cancel paths, and runtime budget.
- Integration: run summaries to T08 and learning evidence to T13; optional T14 prompts.
- Measurable skills: `image_label_quality` and `model_prediction_interpretation`. Model metrics are not student mastery.

## Existing notebook audit

The earlier `LUBNA_T05_T07_T08 (2).ipynb` already contains a TensorFlow/Keras CNN experiment, but it trains on a separate Fruits-360-only dataset with three classes (Apple, Cherry, Tomato), 33,849 training-directory images and 13,810 test images. Its recorded 86.6256% test accuracy is not a T07 result for the current T05 package and must not be reused as such.

The current T05 candidate package is a different, versioned dataset:
- 3,469 assets across 10 canonical classes.
- 2,462 train, 487 validation, 520 test.
- Full asset-level manifest is authoritative.
- All assets remain `REVIEW_REQUIRED` and `approved_for_classroom_use=False`.

## T05 input contract

Read the full `manifests/dataset_manifest.csv` from the metadata ZIP, not the representative samples in the frontend catalog. Required fields include `asset_id`, `class_name`, `split`, `prepared_image_path`, `sha256`, `usage_rights_status`, and `approved_for_classroom_use`.

Training selection may include only assets assigned to the T05 `train` split. Validation and test membership must remain fixed and unchanged. Reject selected IDs from validation/test to prevent leakage.

## Prototype

The companion Colab notebook `T07_CV_Model_Training.ipynb`:
- Loads the T05 metadata and prepared-data ZIPs from the authorized Drive folder.
- Uses the full manifest and validates every prepared path.
- Applies selected asset IDs to the actual training input.
- Keeps validation and test sets fixed.
- Trains a small TensorFlow/Keras CNN with class weighting, early stopping, cancellation-file support, and a runtime budget.
- Reports held-out accuracy, macro precision/recall/F1, per-class metrics, confusion matrix, and prediction review.
- Writes a run summary with dataset/version, selected IDs, split IDs, metrics, status, duration, and errors.

This is an internal experimental prototype only. Do not use it for classroom release or redistribute model/data artifacts while T05 rights are unresolved.

## Integration and open decisions

1. Production run creation, persistence, cancellation, error handling, and classroom authorization must use the shared FastAPI backend and the T03 student/session boundary. The Colab notebook is not the production backend.
2. Align T07 skill IDs `image_label_quality` and `model_prediction_interpretation` with the proposed T13 catalog entries `t13-label-quality` and `t13-prediction-errors`, and agree the versioned evidence fields with T03/T13/T15 before emitting learning evidence.
3. Confirm the T08 run-summary contract before finalizing the artifact schema.
4. Confirm T14 prompt handoff only if it is in the accepted vertical slice.
5. Confirm image rights before classroom use, public hosting, or redistribution.

## Acceptance evidence still required

- Run with a real student selection event and prove the selected IDs change the training input.
- Verify selected train IDs are disjoint from fixed validation and test IDs.
- Execute training within the runtime budget and inspect held-out predictions.
- Exercise cancellation and failure paths.
- Verify run metadata is reproducible and consumable by T08.
- Confirm evidence contract compatibility with T13/T15.
- Integrate a training-progress/results view through the approved T03 ActivityAdapter.
