# T08 — Data Quality & Model Improvement

## Current implementation slice

T08 consumes the authenticated T07 run-summary contract; it does not duplicate
the dataset registry, model trainer, artifact store, or student authentication.
A student completes a T07 V1 run, makes a documented training-data change,
and completes a second T07 run (V2). T08 records and compares the two runs.

## Comparison rules

- Both runs must be completed and belong to the same authenticated student
  membership, school, and classroom.
- Dataset ID, version, manifest checksum, category, validation/test fingerprints,
  model configuration, preprocessing, and evaluation protocol must match.
- Both validation and test fingerprints must be valid SHA-256 values and match
  across runs. A changed or missing fingerprint makes the comparison non-comparable.
  Metric deltas are withheld rather than presented as improvement.
- Model configuration and preprocessing metadata must both be present and match.
- Exact added and removed training asset IDs are recorded.
- Missing or invalid metrics remain missing; they are never coerced to zero.
- Accuracy and macro F1 are model outcomes, not student mastery.
- Only a fresh, server-graded T15 attempt may become learning evidence.
- T05 candidate and classroom-release flags remain unchanged.

## API

POST /v1/schools/{school_slug}/cv/comparisons

Request fields: v1_run_id, v2_run_id, change_type (class_balance or
data_quality_improvement), and rationale (student explanation of the change).

The response includes comparison identity, dataset provenance, fixed evaluation
identity, exact training asset additions/removals, metric deltas, comparability
reasons, and student_mastery_emitted=false.

## Student-side integration status

The existing T07 panel now retains the last eight completed runs for the active panel session. After a second run, the student can select V1/V2, explain the data change, and request the comparison through the existing Flutter authenticated CV bridge. The panel currently records data-quality/diversity changes only. T07 still requires exactly ten images per class, so a true imbalanced-versus-balanced retraining experiment needs an agreed T07 contract extension; the UI does not claim to demonstrate class-count balancing yet.

## Verification on the current branch head

GitHub Actions completed successfully for commit b4cbe0d4b550cad7b48fc29b81b161abb12bf2f0:

- Scaffold CI: PASS
- Backend pytest and full Alembic migration-chain SQL render: PASS
- Hybrid TypeScript type-check and production build: PASS
- Hybrid preview and micro-challenge bridge tests: PASS
- T07/T08 two-run comparison Playwright bridge test: PASS
- Flutter analysis and tests: PASS

These checks use synthetic fixtures. They do not replace the required end-to-end
retraining run against the privately mounted T05 candidate workspace.

## Dependencies and remaining work

- T05 PR #25 remains a draft candidate; its generated workspace must be mounted
  privately for model runs. No classroom or redistribution approval is implied.
- T07 PR #28 remains a draft stacked on T15 PR #24. T08 is stacked on T07.
- The student-facing guided correction and metric-comparison panel is not yet
  wired to this API.
- T13/T15 must confirm final evidence mapping before T08 links learning evidence.
  Existing t13-class-balance content is present in T15, but its T13 catalog status
  is still synthetic/demo. data_quality_improvement has no approved T13 skill ID.
- End-to-end retraining requires the private T05 workspace and optional ML runtime;
  CI unit tests cannot substitute for that run.