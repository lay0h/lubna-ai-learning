# T18 graduation release candidate

Review `integration/final-release-candidate` against `main`. The verified
functional snapshot is `991e6eeb855e8ebf93730f55fe4b31f2cac109e6`.
The submission documentation and attribution follow that snapshot without
changing runtime or notebook files. The draft PR identifies the documentation
head SHA and its checks.

**Decision: CONDITIONAL GO.** Open the draft for review. Keep the final main
merge on hold until the prepared-data T07/T08 run is accepted and team
review is complete. Keep feature PRs and issues open during review.

## Pinned sources

| Source | SHA |
| --- | --- |
| Graduation foundation | `10fe6e2f2d62cc8001a4ae45e09eb6aa24675ae1` |
| Integrated T02/T06 | `099265f66074c655b2374a280f352e249ecbec5d` |
| T05 dataset and original EDA | `75bbc660569551ab3cc70d767c2f2b65129c6c2b` |
| Updated T05 attribution text | `fe02c6fdef3b6d509d010de8f0caf2d24e9494ce` |
| Aligned T07/T08 delivery | `e4655a2af9990e6d5f2ef4d598adba5d8eab7720` |
| Preview design reference | `2631e7b606ba088279d4d31f95561f0d8771f130` |
| T04 research PR #33 | `7883dc9e8cde65a1b927db27d0c6d6a4bfa3628c` |
| T14 research PR #31 | `f3fce70aac03a49c420bd1dda05d29fb0e2b91fa` |

## Acceptance record

The [exact functional snapshot CI](https://github.com/lay0h/lubna-ai-learning/actions/runs/48034289457)
completed successfully. The signed-in browser check used synthetic accounts,
the production Flutter/React web build, FastAPI and disposable PostgreSQL.
The tests for the CV bridge and T07/T08 APIs use synthetic submissions and
stub training.

| Requirement | Status | Evidence and scope |
| --- | --- | --- |
| Release candidate build and automated tests | PASS | 242 backend tests. Flutter analysis and widget tests, Flutter web and React production builds, Arabic viewport and keyboard checks, and T15/CV bridge checks passed. |
| Single Alembic head | PASS | Fresh test database upgraded through `0009_t08_class_balance`. No preview migrations. |
| Registration, session and isolation | PASS | Synthetic student registration and teacher sign-in in the browser. Role, school and classroom scoping in backend tests. |
| Arabic RTL and accessibility | PASS | Automated responsive and keyboard checks on the browser and Flutter widget checks. |
| Native-device and full assistive-technology acceptance | NOT RUN | Requires a manual QA pass. |
| Camera-off and microphone-off web journey | PASS | Browser smoke passed with neither permission granted. Reviewed student paths declare neither platform permission. |
| Camera consent, revocation and device research validation | NOT RUN | Camera runtime remains disabled. |
| Persisted learning and locked curriculum | PASS | All three T02 lessons, RGB practice and hints, reload/resume and the locked Detective case. |
| T15 → T13 independent evidence and replay | PASS | Authenticated API and backend tests verify one independent observation and no additional observation on replay. Guided work and RGB practice remain outside independent mastery. |
| T05 EDA and data/evaluation provenance | PASS | Original notebook Git blob `681c1fbfe160ad7a37c814b4bfef80d33755bbdd`; contract and recorded split hashes, plus four catalog cases. A contributor reported a fresh Colab Run all on December 6, 2026. |
| T07 held-out report and T08 comparison contract | PASS | Archived held-out summaries recomputed from confusion matrices. Automated tests exercise fixed fingerprints, trained-model metadata and rejection of non-comparable runs. |
| Real T07/T08 run through the integrated app | BLOCKED | Authorized prepared T05 workspace unavailable in QA. |
| Checked-in secrets | PASS in scope | Credential-pattern scan of 247 changed text/notebook files in the functional candidate found no matches. Binary assets and full Git history were outside this scan. The submission update adds only docs and a CI trigger. |

## Academic reproducibility

- [T05 original EDA notebook](../datasets/t05/T05_Dataset_Library_V2_Validated.ipynb)
  and [contract](../datasets/t05/dataset_contract.json) record 3,320 candidate
  images, 10 classes, and a 2,324/498/498 train/validation/test split. Manifest
  SHA-256 is `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`.
  [Attribution and source licenses](../datasets/t05/README.md#dataset-sources--attribution)
  accompany the pinned revisions. Classroom use and redistribution await
  asset-rights and rollout approval.
- [T07 method](T07_CV_MODEL_TRAINING.md#reproducible-fruits-and-sports-balls-held-out-evaluation)
  uses frozen MobileNetV2 features, StandardScaler and logistic regression.
  The [archived held-out report](../ai/computer-vision/reports/t07-held-out-evaluation.json)
  contains confusion matrices and per-class metrics. Fruits scored 63.56%
  accuracy and 0.6264 macro F1 on 225 test images. Sports Balls scored 79.17%
  and 0.7815 on 48. QA recomputed the metrics from the archive without retraining.
- [T08](T08_DATA_QUALITY_MODEL_IMPROVEMENT.md) compares two completed runs from
  the same student, dataset and category with identical held-out split
  fingerprints, preprocessing and model configuration. It records exact
  added/removed training IDs and suppresses deltas for non-comparable runs.
  Historical Colab comparisons were validation-only. The authenticated
  integrated reproduction stays blocked.
- [T13/T15 report](T13_T15_EVALUATION_REPORT.md) distinguishes provisional
  BKT tested with synthetic event histories, archived V1/V2 hosted
  aggregates, and post-revision deterministic item checks. Hosted accepted
  proposals per request were 4/5 and 5/5. Acceptance per successful response
  was 4/4 and 5/5. The hosted run predates the item revision. Human item review,
  calibrated mastery and learning-gain evidence remain pending.
- [T04 RAG notebook](../notebooks/LABNA_RAG_T04_Reviewed.ipynb) retains
  retrieval and generation research, including historical execution errors.
  Curriculum approval, grounding, privacy and runtime acceptance are pending.
- [T14 adult notebook](../research/t14/LABNA_Image_detection.ipynb) and
  [handoff](T14_CV_ENGAGEMENT_HANDOFF.md) report 34/36 matching trials after
  calibration on the same adult dataset. The reference policy passed 28
  synthetic checks. Independent evaluation and learner runtime acceptance
  remain pending.

## Reproduce and review

1. **Signed-in candidate.** Follow the [README launch instructions](../README.md#run-the-signed-in-candidate-locally).
   In `backend/`, set `LUBNA_TEST_DATABASE_URL` to an empty disposable
   loopback PostgreSQL database named `lubna_test_graduation`. Run
   `uv run --locked alembic heads` and `uv run --locked pytest -q`.
   The [workflow](../.github/workflows/t07-cv-validation.yml) shows the
   complete synthetic browser smoke setup. Use bank mode for no paid calls.
2. **Prepare images.** Maljumhur runs the [pinned T05 notebook](../datasets/t05/T05_Dataset_Library_V2_Validated.ipynb)
   in an authorized runtime or provides its existing verified prepared
   workspace through team-approved private storage. Verify the manifest
   and split hashes before mounting it at `LUBNA_CV_DATASET_ROOT`. Set a
   separate private path for `LUBNA_CV_MODEL_DIR`. Keep classroom access off.
3. **Verify the integrated experiment.** In an isolated authorized instance,
   enable `LUBNA_CV_STUDENT_ENABLED=true` for the synthetic student. Complete a
   balanced baseline and a second run with a documented training-only
   intervention and identical evaluation fingerprints. Persist the pair at
   `POST /v1/schools/{school_slug}/cv/comparisons`. Attach redacted run and
   comparison IDs, manifest and split-fingerprint evidence, accuracy, macro
   F1 and comparison outcome. To reproduce the separate archived experiment,
   install `ai/computer-vision/requirements.txt` and use the [T07 runner](T07_CV_MODEL_TRAINING.md#reproducible-fruits-and-sports-balls-held-out-evaluation).

### Main merge conditions

- **Maljumhur** supplies the authorized, verified workspace and real T07/T08
  run with the evidence above. Keep CV default off for classroom deployment
  pending attribution, permissions and rollout approval.
- **Fay1Altheeb** reviews auth/curriculum boundaries, locked progression and
  the exclusion of T04/T14 research from the student runtime.
- **Lujainalibrahim** reviews the integrated T02/T06 content and records which
  remaining lab scope goes forward separately.
- **lay0h (T18)** confirms the exact draft head's passing required checks,
  validates the synthetic journey and replay rules, and obtains maintainer
  approval of the diff against refreshed `main`. Merge only after the above
  evidence is recorded. Leave feature PRs and issues untouched until a
  separate closure review.

### Track closure matrix

| Track | Owner | After merge | Scope or remaining gate |
| --- | --- | --- | --- |
| T01 [#1](https://github.com/lay0h/lubna-ai-learning/issues/1) | Fay1Altheeb | Already closed | Verify registration and role isolation on the merged build. |
| T02 [#2](https://github.com/lay0h/lubna-ai-learning/issues/2) | Lujainalibrahim | Eligible after scoped owner acceptance | All three lessons work. Confirm age-appropriate content and evidence mapping, or keep the issue open for outstanding cross-track acceptance. |
| T03 [#3](https://github.com/lay0h/lubna-ai-learning/issues/3) | Fay1Altheeb | Eligible after owner acceptance | Shared shell, two labs, persistence and handoff passed. Confirm merged curriculum contract. |
| T04 [#4](https://github.com/lay0h/lubna-ai-learning/issues/4) | Fay1Altheeb | Keep open | Authenticated tutor, grounding, curriculum and privacy acceptance. |
| T05 [#5](https://github.com/lay0h/lubna-ai-learning/issues/5) | Maljumhur | Keep open | Prepared asset access and classroom rights/approval. |
| T06 [#6](https://github.com/lay0h/lubna-ai-learning/issues/6) | Lujainalibrahim | Keep open | Remaining walkthrough and resolution work. |
| T07 [#7](https://github.com/lay0h/lubna-ai-learning/issues/7) | Maljumhur | Keep open until real-run acceptance | Authenticated real training and held-out evaluation. |
| T08 [#8](https://github.com/lay0h/lubna-ai-learning/issues/8) | Maljumhur | Keep open until real comparison acceptance | Persisted real baseline/intervention and split provenance. |
| T09 [#9](https://github.com/lay0h/lubna-ai-learning/issues/9) | Fay1Altheeb | Keep open | Production Language Patterns integration. |
| T10 [#10](https://github.com/lay0h/lubna-ai-learning/issues/10) | Fay1Altheeb | Keep open | Production Language Prediction integration. |
| T11 [#11](https://github.com/lay0h/lubna-ai-learning/issues/11) | Lujainalibrahim | Keep open | Full Detective lesson grading and persistence. |
| T12 [#12](https://github.com/lay0h/lubna-ai-learning/issues/12) | Lujainalibrahim | Keep open | Full Prompt Lab grading and persistence. |
| T13 [#13](https://github.com/lay0h/lubna-ai-learning/issues/13) | lay0h | Keep open | Cross-lab rollout and persisted teacher approval integration. Provisional BKT remains in use. |
| T14 [#14](https://github.com/lay0h/lubna-ai-learning/issues/14) | Fay1Altheeb | Keep open | Consent, revocation, device and privacy acceptance. |
| T15 [#15](https://github.com/lay0h/lubna-ai-learning/issues/15) | lay0h | Keep open | Human item review and T16/T17 progress integration. |
| T16 [#16](https://github.com/lay0h/lubna-ai-learning/issues/16) | Lujainalibrahim | Keep open | Persisted classroom approvals, bounds and audit trail. |
| T17 [#17](https://github.com/lay0h/lubna-ai-learning/issues/17) | Lujainalibrahim | Keep open | Live progress adapter and final mission acceptance. |
| T18 [#18](https://github.com/lay0h/lubna-ai-learning/issues/18) | lay0h | Keep open until release acceptance | Real-data gate, exact head QA, and team sign-off. |
