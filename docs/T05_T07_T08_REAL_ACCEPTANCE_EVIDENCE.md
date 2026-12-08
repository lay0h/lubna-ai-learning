# T05 → T07 → T08 real-data acceptance evidence

**Review date:** 2026-12-08  
**Repository:** https://github.com/lay0h/lubna-ai-learning  
**Release-candidate base:** `integration/final-release-candidate`  
**Release-candidate commit:** `52df96ed323925f138d7e4b2402b1b0c32c77bd4`

## Executive result

This record verifies the existing offline, real-image T07 V1/V2 experiment and independently rechecks the saved T08 comparison against the release-candidate `backend/app/services/cv_improvement.py`.

- **Offline T05 data verification:** PASS (recorded in the completed Colab run; 3,320 images, manifest and asset checks).
- **Offline T07 V1/V2 training:** PASS (two completed calls to the repository's `train_cv_model` implementation).
- **Offline T08 comparison:** PASS (the comparison recomputed from the saved reports exactly matches `T08_FRUITS_COMPARISON.json`).
- **Authenticated integrated API run:** **NOT RUN**.
- **Persisted PostgreSQL comparison row:** **NOT CREATED**.
- **Overall real API acceptance gate:** **BLOCKED / NOT PASS**.

This document deliberately does not equate offline training with the required authenticated application acceptance.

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
| Usage-rights status | `REVIEW_REQUIRED` |

The completed Colab notebook records all 3,320 image checks passing with zero missing images and zero SHA-256 mismatches. The candidate approval flags remain unchanged.

The older 91.6 MB prepared-data archive was excluded from this acceptance: its manifest contains 3,469 records and SHA-256 `36bd10e93228bf8aaa8c4a4d0181965494e6198ed8255bbd2161b4da7b9f1c79`, which does not match the authoritative 3,320-record candidate. It was not used for the reported V1/V2 experiment.

## 2. Offline T07 training evidence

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

## 3. Fixed evaluation identity

| Identity | SHA-256 | V1/V2 |
|---|---|---|
| Manifest | `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e` | Match |
| Validation split | `69065f91ae41ea8d95550d5fbd3c5a11d40c9e0662e8e28aec38fba8cf89241a` | Match |
| Held-out test split | `c7d5365b926468a48c0ce69723c4a4692dd3e0406c7a97910069b581db8722df` | Match |

The V1/V2 selected asset IDs differ; the validation and test fingerprints do not.

## 4. T08 offline comparison recheck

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

## 5. What remains for the required API acceptance

The following steps remain mandatory before the gate can be marked PASS:

1. Mount the exact 3,320-image prepared workspace privately at `LUBNA_CV_DATASET_ROOT`; verify the manifest SHA above.
2. Provision a disposable loopback PostgreSQL database and apply the complete Alembic chain through `0009_t08_class_balance`.
3. Set a private `LUBNA_CV_MODEL_DIR`, enable `LUBNA_CV_STUDENT_ENABLED=true` only in this isolated synthetic test, and keep classroom release approval false.
4. Seed the synthetic school and student, authenticate through `POST /v1/schools/{school_slug}/auth/session`, and obtain the train-only catalog.
5. Create a balanced V1 and an imbalanced V2 through `POST /v1/schools/{school_slug}/cv/runs`; poll the authenticated run endpoint until both are completed.
6. Submit `POST /v1/schools/{school_slug}/cv/comparisons` with the two API-created run IDs and `change_type=class_balance`.
7. Verify the `CVRunComparison` row in PostgreSQL and record the API run IDs, comparison ID, result summaries, matching fingerprints, and model artifact checksums.
8. Attach redacted evidence to the release-candidate review. Do not emit BKT/mastery evidence from model metrics or training completion.

### Execution limitation for this record

The 1.11 GB `LUBNA_T05_V2_Final_Backup.zip` is stored in private Drive, but the prepared workspace was not mounted in this execution environment. The available local prepared-data ZIP is the older 3,469-record artifact described above and was rejected. This environment also has no PostgreSQL server, no installed `psycopg` driver or TensorFlow runtime, and no outbound package-network access. Therefore the authenticated API experiment and database persistence were not attempted or represented as successful.

## 6. Safety and scope

- No T05, T07, T08, T13, or T15 source code or shared contracts are changed by this evidence record.
- No model accuracy, Macro F1, or training completion is learner mastery evidence.
- Camera participation is not required.
- No raw images, secrets, student data, or model binaries are committed.
- T05 remains a technical candidate pending attribution, licensing, and classroom-release review.

**Acceptance status:** offline evidence verified; authenticated API acceptance remains **NOT RUN**.
