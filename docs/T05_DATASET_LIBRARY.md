# T05 — Interest-Based Dataset Library

## Purpose

Provide documented, relevant image collections for classroom experiments. Learners can browse a topic and choose labeled samples. T05 supplies data and selection metadata; it does not train a separate ML model.

## Verified candidate collections

The uploaded metadata and prepared-data ZIPs were inspected and reconciled on 2026-12-06.

| Label | Images | Train | Validation | Test |
|---|---:|---:|---:|---:|
| apple | 500 | 361 | 64 | 75 |
| cherry | 500 | 361 | 64 | 75 |
| tomato | 500 | 361 | 64 | 75 |
| cat | 500 | 350 | 75 | 75 |
| dog | 500 | 350 | 75 | 75 |
| horse | 500 | 350 | 75 | 75 |
| basketball | 86 | 60 | 13 | 13 |
| football | 151 | 105 | 23 | 23 |
| tennis_ball | 123 | 87 | 18 | 18 |
| volleyball | 109 | 77 | 16 | 16 |
| **Total** | **3,469** | **2,462** | **487** | **520** |

Source collections:
- Fruits: Fruits-360 3-body problem.
- Animals: Rapidata/Animals-10.
- Sports balls: AIOmarRehan/Sports-Balls.

## Manifest handoff

The metadata ZIP contains:
- `dataset_manifest.csv/json`: canonical per-asset inventory and joined metadata.
- `class_manifest.csv/json`: class counts and split totals.
- `split_manifest.csv`: asset split assignments.
- `provenance_manifest.csv`: source URLs, pinned revisions, original labels/splits, and hashes.
- `licensing_manifest.csv`: per-asset rights review and attribution fields.
- `dataset_contract.json`: required fields, allowed splits, canonical labels, and usage policy.

The prepared-data ZIP contains the image files under `data/splits/<split>/<class_name>/`. The manifest's absolute Colab paths reconcile exactly after removing the `/content/T05_Dataset_Library/` prefix.

## Verification evidence

The uploaded reports and independent ZIP reconciliation confirm:
- 3,469 manifest records and 3,469 prepared images.
- All 3,469 prepared paths exist in the ZIP.
- SHA-256 digests match for all 3,469 images.
- No invalid or missing images.
- No duplicate asset IDs, prepared paths, or exact-content duplicate groups.
- No SHA-256 hash occurs in more than one split.
- Structural manifest validation passed; provenance, labels, splits, and rights metadata are present for all assets.

Known limitations from the validation report:
- Exact-hash checks do not identify near-duplicate images.
- Sports-Balls project splits are derived from the only source split exposed in this run; they are not official source benchmark splits.
- Source licenses and image-level rights require human review.

## Rights and classroom release

**Current status: candidate only; not approved for classroom use or redistribution.**

All 3,469 assets have `usage_rights_status=REVIEW_REQUIRED` and `approved_for_classroom_use=False`. The source register reports unknown license terms for all three collections, and attribution is still to be confirmed. Technical validation is not legal permission. A responsible reviewer must verify the source terms, underlying image rights, attribution, redistribution permissions, and any conditions before approval.

## Student selection view

The browser feature in `apps/web/src/features/data-learning` renders category counts and catalog example records. On confirmation it emits `lubna:dataset-selected` with dataset ID/version, release status, selected asset IDs, and selected asset metadata. The examples in `catalog.json` are representative records, not the full inventory. The host activity must validate selected IDs against the full manifests and enforce the release gate and classroom authorization.

## Integration

- T07 consumes the dataset ID/version, labels, splits, provenance, and approved asset paths for training experiments.
- T08 consumes the same versioned manifests and validation evidence for data-quality experiments.
- T06 may use approved sample assets after paths and rights are verified.
