# T05 → T07 → T08 real-data acceptance evidence

**Review date:** 2026-12-08
**Repository:** https://github.com/lay0h/lubna-ai-learning
**Release-candidate base:** `integration/final-release-candidate`
**Release-candidate commit:** `52df96ed323925f138d7e4b2402b1b0c32c77bd4`

## Executive result

This record now contains both the earlier offline experiment and the completed real authenticated API acceptance.

- **Offline T05 data verification:** PASS (3,320 candidate images, pinned manifest and split checks).
- **Offline T07 V1/V2 training:** PASS (two completed runs using the repository training implementation).
- **Offline T08 comparison:** PASS (recomputed comparison matches the archived report).
- **Authenticated integrated API run:** **PASS** (GitHub Actions run [#48120156019](https://github.com/lay0h/lubna-ai-learning/actions/runs/48120156019)).
- **Persisted PostgreSQL comparison row:** **PASS** (Comparison ID `a8dfd59b-966f-4e82-b183-27e22af88db6`).
- **Overall real API acceptance gate:** **PASS** on the reviewed PR branch; PR #39 is ready for review and has not been merged.

The automated run rebuilt the exact T05 V2 workspace from pinned public source revisions, verified the manifest and split identities, trained two distinct runs through the authenticated student API, persisted the T08 comparison, verified model checksums and PostgreSQL records, and kept classroom approval flags false.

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

## 5. Authenticated API acceptance

| Field | Verified value |
|---|---|
| GitHub Actions run | [#48120156019](https://github.com/lay0h/lubna-ai-learning/actions/runs/48120156019) |
| Acceptance status | `PASS` |
| Dataset | `lubna-interest-collections` / `2.0.0-candidate` |
| Manifest SHA-256 | `fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e` |
| Source revisions | Pinned Fruits-360, Animals-10 and Sports-Balls revisions recorded in the evidence artifact |
| Synthetic authenticated student | `student` in isolated `synthetic` school |
| PostgreSQL | Disposable PostgreSQL 16; Alembic migrated through `0009_t08_class_balance` |

### API-created runs and saved models

| Field | V1 baseline | V2 class-balance experiment |
|---|---|---|
| API run ID | `473bd15d-12bb-465d-ab98-a106f684f201` | `db771e3b-044b-41d1-b9c4-eff89bc71a8b` |
| Selection mode | `balanced` | `class_balance_experiment` |
| Training class counts | 10 / 10 / 10 | 20 / 10 / 5 |
| Training samples | 30 | 35 |
| Held-out validation/test | 225 / 225 | 225 / 225 |
| Model ID | `t07-fruits-473bd15d-12bb-465d-ab98-a106f684f201` | `t07-fruits-db771e3b-044b-41d1-b9c4-eff89bc71a8b` |
| Model SHA-256 | `3e5f070f8135e0983150d33224c7f92798073f142e3661de3bf9feb8fa16aac3` | `cab5a8551b7e84dffdbfc04c6694d3fee3dae286a7b7546bf761c1896565298e` |
| Artifact size | 63,636 bytes | 63,652 bytes |

### Real held-out results

The experiment used three fruit classes with 75 held-out test images per class. It did not train on all 3,320 images; the complete candidate was used as the validated source library, and the API selected the stated training examples.

| Metric | V1 | V2 | Delta |
|---|---:|---:|---:|
| Test accuracy | 63.56% | 54.67% | -8.89 percentage points |
| Test macro F1 | 0.6264 | 0.5078 | -0.1186 |

V1 test confusion matrix (class order `apple, cherry, tomato`):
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

The V2 decrease is a valid experimental result. It is not reported as a model improvement.

### T08 comparison and safety verification

- Comparison ID: `a8dfd59b-966f-4e82-b183-27e22af88db6`.
- `comparable=true`; no comparison rejection reasons.
- `change_type=class_balance`.
- V1/V2 validation fingerprint: `69065f91ae41ea8d95550d5fbd3c5a11d40c9e0662e8e28aec38fba8cf89241a`.
- V1/V2 held-out test fingerprint: `c7d5365b926468a48c0ce69723c4a4692dd3e0406c7a97910069b581db8722df`.
- Both training runs completed and are persisted in PostgreSQL.
- The comparison row is persisted and its stored payload matches the API response.
- Both model artifact checksums were verified against the saved files.
- `student_mastery_emitted=false`; model metrics and training completion did not update BKT.
- `classroom_release_ready=false` and `approved_for_classroom_use=false`.
- Camera was not required.

### Downloadable run artifacts

The GitHub Actions run contains two private-repository artifacts:
- `lubna-real-t05-t07-t08-acceptance-evidence` (redacted evidence JSON).
- `lubna-real-t07-api-models` (the two `classifier.joblib` files; no raw images or source archives).

Download them from the [Actions run](https://github.com/lay0h/lubna-ai-learning/actions/runs/48120156019). The artifacts follow the repository's Actions retention policy; they are not a permanent production model registry.

## 6. Remaining approvals and scope

The technical real-data API acceptance gate is **PASS**. The following are separate rollout/release decisions and must not be inferred from that result:

1. Review and merge PR #39, which adds the reproducible acceptance workflow, the compatible isolated CV runtime, and its runner/documentation.
2. Complete T05 attribution, asset-rights and classroom-use approval. The dataset remains a candidate and all classroom approval flags remain false.
3. Provision a permanent private model-artifact location for deployment. The CI artifacts are evidence and short-lived handoff files, not production hosting.
4. Complete independent T13/T15 skill-mapping approval. CV metrics remain separate from learner mastery.
5. Complete T18's exact-main post-merge QA and team sign-off.

