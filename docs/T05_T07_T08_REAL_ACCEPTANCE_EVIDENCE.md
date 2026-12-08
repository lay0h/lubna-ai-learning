# T05 → T07 → T08 real-data acceptance evidence

**Review date:** 2026-12-08
**Repository:** https://github.com/lay0h/lubna-ai-learning
**Release-candidate base:** `integration/final-release-candidate`
**Release-candidate commit:** `52df96ed323925f138d7e4b2402b1b0c32c77bd4`

## Executive result

This record preserves the earlier offline Colab evidence and the latest authenticated API acceptance executed by GitHub Actions.

- **T05 V2 reconstruction and manifest verification:** PASS (3,320 images, 10 classes, exact 2,324/498/498 splits and pinned manifest).
- **Offline T07 V1/V2 training and offline T08 comparison:** PASS (historical Colab evidence retained below).
- **Authenticated integrated API V1/V2 training:** PASS (two distinct completed runs using a synthetic authenticated student).
- **Persisted PostgreSQL T08 comparison:** PASS (the API-created comparison row was read back and matched the API response).
- **Database row-level isolation:** PASS (runtime role is non-superuser and NOBYPASSRLS; cross-school reads of both run and comparison rows were denied).
- **Overall real API acceptance gate:** **PASS** in [GitHub Actions run #48121924543](https://github.com/lay0h/lubna-ai-learning/actions/runs/48121924543).

The acceptance is isolated and synthetic. It does not approve classroom release, image redistribution, or production deployment.

## 1. Dataset identity

| Field | Verified value |
|---|---|
| Dataset | `lubna-interest-collections` |
| Version | `2.0.0-candidate` |
| Manifest SHA-256 | `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e` |
| Records | 3,320 across 10 classes |
| Train / validation / test | 2,324 / 498 / 498 |
| Classroom release | `false` |
| Classroom approval | `false` |
| Per-asset usage-rights status | `SOURCE_LICENSE_DECLARED` in `licensing_manifest.csv` (3,320 assets) |

The completed Colab notebook records all 3,320 image checks passing with zero missing images and zero SHA-256 mismatches. Each selected asset inherits its pinned source's published license, license URL, attribution, and obligations in the dedicated licensing manifest. Per-asset classroom-use eligibility is true under those terms; the top-level `classroom_release_ready` remains false as a separate product rollout gate.

The older 91.6 MB prepared-data archive was excluded from this acceptance: its manifest contains 3,469 records and SHA-256 `36bd10e93228bf8aaa8c4a4d0181965494e6198ed8255bbd2161b4da7b9f1c79`, which does not match the authoritative 3,320-record candidate. It was not used for the reported V1/V2 experiment.

## 2. Integrated authenticated API acceptance

**Workflow:** [T05 T07 T08 Real API Acceptance — run #48121924543](https://github.com/lay0h/lubna-ai-learning/actions/runs/48121924543)
**PR:** [#39 — real T05 → T07 → T08 acceptance](https://github.com/lay0h/lubna-ai-learning/pull/39)
**Checked-out source commit:** `58734ab54c587a627b1f019a26dc30fe6d4803d9`

### Dataset rebuilt and verified in CI

| Field | Verified value |
|---|---|
| Dataset | `lubna-interest-collections` |
| Version | `2.0.0-candidate` |
| Manifest SHA-256 | `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e` |
| Images / classes | 3,320 / 10 |
| Train / validation / test | 2,324 / 498 / 498 |
| Classroom release / approval | `false / false` |

The notebook reconstructed the workspace from the pinned public source revisions in an isolated runner. All asset checks and manifest/split verification passed. The private Drive backup and the older 3,469-record archive were not used.

### Authenticated T07 API runs

| Field | V1 baseline | V2 class-balance experiment |
|---|---|---|
| API run ID | `dca9ff4a-5783-4a60-bace-486b2fac5226` | `021f4d15-d5f6-4597-904f-0d4119bcab35` |
| Selection mode | `balanced` | `class_balance_experiment` |
| Actual training counts | 10 / 10 / 10 | 20 / 10 / 5 |
| Model ID | `t07-fruits-dca9ff4a-5783-4a60-bace-486b2fac5226` | `t07-fruits-021f4d15-d5f6-4597-904f-0d4119bcab35` |
| `classifier.joblib` SHA-256 | `b3fea85cfbc2cd5bd2f0853051a236dd506aed8f8b4f1c31e3ea6376748eec69` | `3bc5ec481c10a7cf724fb14b0250916cc452ff8d7f842280a3194b001c1e1680` |
| Artifact size | 63,636 bytes | 63,652 bytes |

Both runs completed through the authenticated FastAPI endpoints. The same synthetic student, dataset, category, model configuration, preprocessing and held-out evaluation protocol were used.

### Held-out results

Class order for confusion matrices: `apple, cherry, tomato`.

| Metric | V1 | V2 | Delta |
|---|---:|---:|---:|
| Test accuracy | 63.56% | 54.67% | -8.89 percentage points |
| Test Macro F1 | 0.6264 | 0.5078 | -0.1186 |

V1 test confusion matrix:
```text
[[64,  2,  9],
 [28, 45,  2],
 [18, 23, 34]]
```

V2 test confusion matrix:
```text
[[67,  1,  7],
 [33, 40,  2],
 [25, 34, 16]]
```

The V2 intervention reduced held-out performance. This is a valid experimental outcome; no improvement is claimed or guaranteed.

### Fixed evaluation identity

| Fingerprint | SHA-256 | V1/V2 |
|---|---|---|
| Validation split | `69065f91ae41ea8d95550d5fbd3c5a11d40c9e0662e8e28aec38fba8cf89241a` | Match |
| Held-out test split | `c7d5365b926468a48c0ce69723c4a4692dd3e0406c7a97910069b581db8722df` | Match |
| Selected training assets | Different hashes | Expected intervention |

### T08 persisted comparison

- **Comparison ID:** `30c68287-b4f4-42cc-9e1d-c48a9267689f`
- `change_type=class_balance`
- `comparable=true`, with no comparison rejection reasons.
- PostgreSQL comparison row was read back and matched the API response.
- The comparison records the changed training assets and actual metric deltas.
- `student_mastery_emitted=false`.

### Isolation and safety verification

- Authenticated synthetic student session: PASS.
- Both API-created run rows and the comparison row persisted: PASS.
- Database runtime role: non-superuser, `NOBYPASSRLS`.
- Cross-school RLS read of both run and comparison rows: denied as expected.
- Classroom release and approval flags remained false.
- Camera was not required.
- Model metrics and training completion did not emit BKT/T13 mastery evidence.

The run uploaded a redacted evidence JSON and the two small classifier artifacts as private GitHub Actions artifacts with 30-day retention. These are temporary CI artifacts, not permanent production model storage. No raw images or image archives were uploaded or committed.

## 3. Offline T07 training evidence

Both runs used the Fruits category with class order `apple, cherry, tomato`, the same candidate manifest, the same held-out validation/test identities, and the same model/preprocessing configuration.

| Field | V1 baseline | V2 class-balance experiment |
|---|---|---|
| Offline run ID | `15c683b7-001f-485d-ab48-14784ba97500` | `82ec3ae6-6529-49d2-b9aa-7449bbad1b3d` |
| Selection mode | `balanced` | `class_balance_experiment` |
| Training class counts | 10 / 10 / 10 | 20 / 10 / 5 |
| Training samples | 30 | 35 |
| Validation samples | 225 | 225 |
| Test samples | 225 | 225 |
| Duration | 34.37 s | 33.34 s |
| Model ID | `t07-fruits-15c683b7-001f-485d-ab48-14784ba97500` | `t07-fruits-82ec3ae6-6529-49d2-b9aa-7449bbad1b3d` |
| `classifier.joblib` SHA-256 | `dc0e2d80241629f1225ca5f3589a2c6a149278d70adf24b5102493f1d3a56fed` | `6c339b5cac9ff142627aa6d3eecbebe707d8002e4b7315c5582de2dab74991fa` |

### Model configuration

- Frozen ImageNet MobileNetV2 feature extractor, 224×224 RGB, 1,280 features.
- StandardScaler followed by LogisticRegression.
- Solver `lbfgs`, `C=1.0`, `max_iter=1000`, random seed 42.
- Aspect-ratio-preserving padding, bilinear resampling, black padding, MobileNetV2 `preprocess_input`.

### Held-out metrics

| Metric | V1 | V2 | Delta |
|---|---:|---:|---:|
| Validation accuracy | 65.78% | 56.00% | — |
| Validation macro F1 | 0.6535 | 0.5110 | — |
| Test accuracy | 63.56% | 54.67% | -8.89 percentage points |
| Test macro F1 | 0.6264 | 0.5078 | -0.1186 |

The negative V2 outcome is valid evidence: the tested class imbalance reduced held-out performance. No improvement is promised or implied.

### Test confusion matrices

Class order for rows and columns: `apple, cherry, tomato`.

V1:
```text
[[64,  2,  9],
 [28, 45,  2],
 [18, 23, 34]]
```

V2:
```text
[[67,  1,  7],
 [33, 40,  2],
 [25, 34, 16]]
```

## 4. Offline fixed evaluation identity

| Identity | SHA-256 | V1/V2 |
|---|---|---|
| Manifest | `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e` | Match |
| Validation split | `69065f91ae41ea8d95550d5fbd3c5a11d40c9e0662e8e28aec38fba8cf89241a` | Match |
| Held-out test split | `c7d5365b926468a48c0ce69723c4a4692dd3e0406c7a97910069b581db8722df` | Match |

The V1/V2 selected asset IDs differ; the validation and test fingerprints do not.

## 5. T08 offline comparison recheck

The saved comparison was recomputed from the two reports using the release-candidate `compare_run_records` implementation. The recomputed object matches the saved `T08_FRUITS_COMPARISON.json` exactly.

- `comparable=true`
- `comparison_reasons=[]`
- `change_type=class_balance`
- Added/removed training asset IDs are recorded in the private evidence report.
- Accuracy delta: `-0.088889`.
- Macro-F1 delta: `-0.118638`.
- `student_mastery_emitted=false`.
- Learning evidence source remains `t15_server_graded_attempt_only`.

This is a local comparison of offline run reports. It has **no API comparison ID** and no persisted `CVRunComparison` row.

## 6. Remaining release and deployment work

The real authenticated API acceptance gate has passed. The remaining work is separate from re-running or rebuilding T05/T07/T08:

1. Review and merge PR #39. The T05/T07 checks and real-data acceptance workflow run again on the merged `main` commit.
2. Provision persistent private storage for the prepared T05 workspace and model artifacts in the deployment environment. The CI run used an isolated runner path; its Actions artifacts expire after 30 days.
3. Keep the TensorFlow/MobileNetV2 runtime and its pretrained backbone weights available in the deployed environment. The uploaded `classifier.joblib` files are the scaler/classifier artifacts, not a standalone bundle of the MobileNetV2 backbone.
4. Preserve the source-specific attribution and license obligations recorded in `licensing_manifest.csv`. The separate top-level `classroom_release_ready` flag remains false until private hosting and product rollout acceptance pass; it is not a missing image-rights permission.
5. Run a separate signed-in student UI smoke for the internal image-preview panel. The API acceptance intentionally left the internal preview switch disabled; this is not a blocker for the authenticated API training/comparison gate.
6. Obtain the T13/T15 owner’s final skill/rubric mapping approval. Model metrics and training completion remain separate from student mastery evidence.
7. Complete the remaining T18 manual QA and cross-track sign-offs.

### Reproducibility environment

The successful CI run rebuilt the authoritative workspace from the notebook's pinned public source revisions and verified the 3,320-image manifest and asset checks. The earlier local limitation (no mounted Drive archive or local PostgreSQL/TensorFlow runtime) no longer blocks the API acceptance because the isolated GitHub Actions job provisions these dependencies itself.

## 7. Safety and scope

- No T05, T07, T08, T13, or T15 source code or shared contracts are changed by this evidence record.
- No model accuracy, Macro F1, or training completion is learner mastery evidence.
- Camera participation is not required.
- No raw images, secrets, student data, or model binaries are committed.
- T05 source-license eligibility is resolved from the pinned dataset publishers' declarations and mapped per asset. The overall product remains a technical candidate pending private hosting, integrated classroom acceptance, and T18 rollout checks.

**Acceptance status:** authenticated real-data API acceptance **PASS** on GitHub Actions run #48121924543; classroom-release and production-deployment approvals remain separate.
