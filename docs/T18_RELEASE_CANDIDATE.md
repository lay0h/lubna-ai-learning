# T18 release candidate and draft PR

Target `main` from `integration/final-release-candidate` after the release
gates below pass. Keep the source PRs and issues open during acceptance.

## Proposed PR title

Integrate the LUBNA graduation release candidate

## Proposed PR description

The candidate combines signed-in T01/T03 lessons, T13/T15 evidence and Arabic
assessment, the tested T02/T06 slices, and the T05/T07/T08 CV pipeline. It
reuses the preview's Arabic font and map/lesson palette in the existing
Flutter/React shell. The live application uses its existing authenticated
navigation and avatar. The preview's additional onboarding, lesson routes,
resets and unlock behavior remain outside the candidate.

T05's original validated Colab notebook is included exactly as committed.
CV remains default off and requires the private prepared workspace for an
authorized experiment. T08 records training-selection changes, completed run
identities and evaluation provenance and withholds metric deltas when the
fixed split identities or other required configuration differ. CV metrics
do not feed mastery.

The T04 and T14 research artifacts are included for reproducibility. The
student app currently requests neither camera nor microphone access and has
no runtime RAG tutor. Keep the corresponding runtime tracks open.

### Pinned source revisions

| Source | SHA |
| --- | --- |
| Graduation foundation | `10fe6e2f2d62cc8001a4ae45e09eb6aa24675ae1` |
| Integrated T02/T06 | `099265f66074c655b2374a280f352e249ecbec5d` |
| T05 dataset and original EDA | `75bbc660569551ab3cc70d767c2f2b65129c6c2b` |
| Aligned T07/T08 delivery | `e4655a2af9990e6d5f2ef4d598adba5d8eab7720` |
| Preview design reference | `2631e7b606ba088279d4d31f95561f0d8771f130` |
| T04 research PR #33 | `7883dc9e8cde65a1b927db27d0c6d6a4bfa3628c` |
| T14 research PR #31 | `f3fce70aac03a49c420bd1dda05d29fb0e2b91fa` |

### Evidence and reproduction

- Run the untouched [T05 validated notebook](../datasets/t05/T05_Dataset_Library_V2_Validated.ipynb)
  in an authorized runtime. The T05 contract records 3,320 candidate images,
  10 classes, a 2,324/498/498 train/validation/test split and the manifest
  SHA-256 `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e`.
- With the checksum-verified candidate workspace privately mounted, follow the
  [T07 runner setup](T07_CV_MODEL_TRAINING.md#reproducible-fruits-and-sports-balls-held-out-evaluation).
  The committed held-out results were Fruits 63.56% accuracy / 0.6264 macro F1
  (225 images) and Sports Balls 79.17% / 0.7815 (48 images). The candidate
  integration did not retrain those models.
- Follow the [T08 experiment contract](T08_DATA_QUALITY_MODEL_IMPROVEMENT.md)
  to run two genuine training jobs and submit a comparison. Historical
  Colab numbers in that document are validation-only. The T08 automated
  checks use synthetic data and stub training. The mounted-data API run is pending.
- Use the [Flutter/React launch instructions](T03_HYBRID_PROTOTYPE.md) and a
  disposable loopback PostgreSQL database. Verify the migration head and run
  the backend suite with `LUBNA_TEST_DATABASE_URL`. Keep `LUBNA_T15_PROVIDER=bank`
  for a paid-call-free smoke. Use the existing synthetic sign-in and assessment
  flows, no child data, and the actual integrated application build.

### Local verification

| Check | Result |
| --- | --- |
| Foundation plus T02/T06 before CV | PASS, 217 PostgreSQL tests |
| Combined candidate backend | PASS, 242 PostgreSQL tests |
| Fresh migration upgrade | PASS, single head `0009_t08_class_balance` |
| Signed-in lesson/T15/T13 API smoke | PASS, completion, one observation, replay and locked lesson |
| React type-check / production build | PASS |
| Dataset catalog and T14 research reference tests | PASS, four catalog cases and 28 synthetic engagement checks |
| T05 notebook format, manifest identity, archived held-out summary | PASS for static format, recorded identity and report recomputation |
| Real prepared-image run, real T08 API experiment, live signed-in Flutter journey | NOT RUN |
| Scoped secret-pattern and student camera/microphone source check | PASS for checked patterns and paths |

### Release gates

- Run a signed-in Flutter/React journey on the exact candidate, including
  Arabic RTL and keyboard use, camera and microphone off, school/classroom
  isolation, persistence/resume and the locked curriculum gate.
- Mount the authorized T05 workspace, reproduce T07 training and capture one
  real persisted T08 comparison with unchanged evaluation fingerprints.
  Confirm image-use permissions and classroom rollout approval before changing
  the default-off gates.
- If the submission requires production tutoring or engagement signals,
  finish the remaining T04/T14 gates below. Keep those capabilities disabled
  until accepted.

### Proposed track-closure map

| Track | Recommendation after review |
| --- | --- |
| T01, T03 | Candidate implementation and API checks are present. Close only after signed-in deployment and shared curriculum acceptance. |
| T02 | All three Discover AI lessons are integrated. Close after the signed-in Arabic browser smoke. |
| T04 | Keep open. Curriculum approval, authenticated tutor, grounding, safety and privacy acceptance are pending. |
| T05 | Import complete; keep open pending reproducible access to prepared assets and classroom release approval. |
| T06 | Keep open. RGB and pixel exploration are integrated. Remaining walkthrough and resolution work are outside this candidate. |
| T07, T08 | Keep open until the real mounted-data training and paired experiment are verified. |
| T09, T10 | Keep open. PRs #29/#30 target preview research. Production language activities, dependency and evidence acceptance are pending. |
| T11, T12 | Keep open. T15 supplemental missions are integrated. The standalone Detective and Prompt Lab activities still need their own authoritative grading/persistence handoff. |
| T13, T15 | Candidate implementation and replay checks are present. Close after the exact-build student journey and owner review. |
| T14 | Keep open. Research and synthetic policy tests are present. Consent, revocation, raw-video audit and device acceptance are pending. |
| T16, T17 | Keep open. T16 needs teacher-scoped persisted approvals and audit, and T17 needs real progress and mastery data wiring. |
| T18 | Keep open until release gates are met and the team accepts the final PR. |
