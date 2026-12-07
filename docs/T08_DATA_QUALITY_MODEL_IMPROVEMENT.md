# T08 — Data Quality & Model Improvement

## Current implementation

T08 reuses the authenticated T07 training API and its versioned run-summary contract. It does not duplicate the dataset registry, model trainer, artifact store, or student authentication.

The current student flow supports:
1. Complete a T07 training run (V1).
2. Change the selected training examples while keeping the same category and fixed evaluation partitions.
3. Complete a second T07 run (V2).
4. Select two completed runs from the active panel session, explain the data change, and request a comparison through the existing Flutter authenticated CV bridge.

The React comparison panel is implemented and wired to `POST /v1/schools/{school_slug}/cv/comparisons`. The panel retains up to eight completed runs for the active panel session; it does not persist this selection across a new panel session.

## Comparison and provenance rules

- Both runs must be completed and belong to the same authenticated student membership, school, and classroom.
- Dataset ID, version, manifest checksum, category, validation/test fingerprints, model configuration, preprocessing, and evaluation protocol must match.
- Both validation and test fingerprints must be valid SHA-256 values and match across runs. A changed or missing fingerprint makes the comparison non-comparable; metric deltas are withheld.
- Model configuration and preprocessing metadata must both be present and match.
- Exact added and removed training asset IDs are recorded.
- Missing or invalid metrics remain missing; they are never coerced to zero.
- Accuracy and macro F1 are model outcomes, not student mastery.
- Only a fresh, server-graded T15 attempt may become learning evidence.
- T05 candidate and classroom-release flags remain unchanged.

## API

`POST /v1/schools/{school_slug}/cv/comparisons`

Request fields: `v1_run_id`, `v2_run_id`, `change_type` (`class_balance` or `data_quality_improvement`), and `rationale`.

The response includes comparison identity, dataset provenance, fixed evaluation identity, exact training asset additions/removals, metric deltas, comparability reasons, and `student_mastery_emitted=false`.

The route scopes both runs to the authenticated membership, school, and classroom. It rejects identical runs, incomplete runs, unchanged training selections, and comparisons with missing or mismatched provenance.

## Current supported data-change type and limitation

The current T07 selection contract requires exactly ten training images per class. The student panel therefore supports a controlled data-quality/diversity change by replacing examples within the same class; it does not currently support changing class counts.

Although the request schema includes `class_balance`, the API deliberately rejects it with `CV_CLASS_BALANCE_UNSUPPORTED`. A genuine class-imbalance experiment requires an agreed T07 contract change, corresponding training-selection and UI changes, and regression tests. Do not remove this guard or claim class-balance retraining is supported without that coordinated change.

## Historical Colab experiment evidence

A previous Colab run trained on the same T05 candidate manifest (`fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`) and compared original and new models on validation data only:

| Category | Training images in the run | Validation images | Original accuracy | New accuracy | Original Macro F1 | New Macro F1 |
|---|---:|---:|---:|---:|---:|---:|
| Fruits | 1,050 (350/class) | 225 | 65.78% | 65.33% | 0.6535 | 0.6195 |
| Sports Balls | 224 (56/class) | 48 | 72.92% | 91.67% | 0.7292 | 0.9172 |

The Colab output explicitly states that the test split was not used and that the original models and original evaluation report were left unchanged. This is evidence of a real offline training/validation experiment, not a completed T08 API comparison: the saved output does not provide the two authenticated T07 run IDs, selected-asset provenance for both versions, or a persisted comparison record required by the current T08 endpoint. Do not present these numbers as held-out test results or as a guaranteed improvement.

The separate committed T07 held-out report evaluates Fruits and Sports Balls on their fixed test partitions. Those category runs are not a V1/V2 pair and must not be compared against each other as model versions.

## Verification status

On the previous T08 branch head `868a8e3ac1af6bb56a6e4293126257f9ed22be8c`, GitHub Actions completed successfully:

- Scaffold CI: PASS
- Backend pytest and full Alembic migration-chain SQL render: PASS
- Hybrid TypeScript type-check and production build: PASS
- Hybrid preview and micro-challenge bridge tests: PASS
- T07/T08 two-run comparison Playwright bridge test: PASS
- Flutter analysis and tests: PASS

These automated checks use synthetic fixtures for the T07/T08 run and comparison flow. They verify API, authorization, provenance checks, and UI/bridge behavior; they do not replace a real V1/V2 retraining comparison through the integrated API using the privately mounted T05 workspace.

## Dependencies and remaining acceptance work

1. Complete one internal end-to-end V1/V2 run through the authenticated T07 API using the privately mounted T05 workspace and optional ML runtime. Verify the two real run summaries, fixed validation/test identities, selected training asset changes, persisted comparison, and student result display.
2. Keep T05 at `classroom_release_ready=false` and `approved_for_classroom_use=false`. Dataset hosting, asset-rights review, classroom authorization, and release approval remain with T05; internal testing does not approve classroom use or redistribution.
3. Obtain the T13/T15 owners' confirmation of stable skill IDs and rubric/evidence mapping before linking T08 learning evidence. The current comparison does not emit T13 mastery evidence. Existing T15 `t13-class-balance` content is not, by itself, proof that the skill is approved in the live T13 catalog; `data_quality_improvement` also has no confirmed T13 skill ID.
4. Keep the current T07 skills (`t13-label-quality` and `t13-prediction-errors`) provisional until the T13/T15 owners confirm the mapping and independent assessment events.
5. Complete cross-track T18 accessibility, camera-off parity, and integrated student-journey acceptance.

T08 must measure the result of a justified data change; it must not promise that V2 improves over V1.