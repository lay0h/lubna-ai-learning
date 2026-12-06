# T05 — Interest-Based Dataset Library

## Purpose

Provide documented, relevant image collections for classroom experiments. Learners can browse a topic and choose labeled samples. T05 supplies data and selection metadata; it does not train a separate ML model.

## Current candidate collections

The Colab preparation summary reports 3,469 unique prepared images across 10 labels:

| Label | Images |
|---|---:|
| apple | 500 |
| cherry | 500 |
| tomato | 500 |
| cat | 500 |
| dog | 500 |
| horse | 500 |
| basketball | 86 |
| football | 151 |
| tennis_ball | 123 |
| volleyball | 109 |

Reported split totals: train 2,462; validation 487; test 520. These counts are preparation outputs and must be reconciled against the attached manifests before declaring a release.

## Required per-asset manifest fields

Each asset record must include:
- `asset_id`: stable unique identifier
- `relative_path`: path within the prepared dataset package
- `source_dataset` and `source_url`: provenance
- `license_id`, `attribution`, and `usage_rights_status`: rights and attribution
- `label`: class label
- `split`: train, validation, or test
- `sha256`: content digest used for duplicate and leakage checks
- `width`, `height`, and `mime_type`: validated asset properties

## Required validation

- Every manifest row references an existing readable image.
- Every image has provenance, usage-rights information, a label, and exactly one split assignment.
- No duplicate asset IDs or exact-content duplicates.
- No content digest occurs across more than one split.
- Manifest class and split totals reconcile with the actual files.
- Usage-rights status is explicit. Candidate or review-required assets are not classroom-release approved.

## Student selection view

The browser feature in `apps/web/src/features/data-learning` renders categories and sample records from `catalog.json`. On confirmation it emits the `lubna:dataset-selected` event with dataset ID, version, and selected asset IDs. The host activity must validate those IDs against the approved manifest and enforce classroom authorization.

## Integration

- T07 consumes the dataset ID/version, labels, and split assignments for model-training experiments.
- T08 consumes the same versioned manifests and validation evidence for data-quality experiments.
- T06 may use approved sample assets for visual-intelligence activities after the image paths and rights are verified.

## Current release status

Candidate only. The Colab summary reports technical checks passed, but the metadata package and prepared assets have not been committed here. Rights review and manifest-to-file reconciliation remain release gates. Do not infer approval from technical validation alone.