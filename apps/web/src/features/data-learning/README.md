# T05 Dataset Library

This feature is a dependency-free browser prototype for the T05 category and sample-selection view. It uses native HTML, CSS, and JavaScript ES modules and does not introduce a framework decision while the repository architecture marks the application stack as pending team review.

## Run locally

Serve this directory with a static HTTP server and open `index.html`. The page fetches `catalog.json`; opening the HTML directly as a `file://` URL may block the request. Run `npm test` in this directory to validate the catalog.

## Verified candidate data package

The uploaded Colab packages were inspected on 2026-12-06:
- 3,469 prepared JPEG images across 10 labels.
- Split totals: 2,462 train, 487 validation, and 520 test.
- All 3,469 manifest paths resolve to an image in the prepared ZIP after removing the Colab-specific `/content/T05_Dataset_Library/` prefix.
- SHA-256 was recomputed for all 3,469 prepared images; every digest matches the dataset manifest.
- 3,469 unique asset IDs; no missing files, duplicate asset IDs, exact duplicate hashes, or split leakage.
- All 3,469 records remain `REVIEW_REQUIRED`; all have `approved_for_classroom_use=False`.

The metadata ZIP contains the full dataset, class, split, provenance, and licensing manifests plus quality, duplicate, leakage, and validation reports. The prepared ZIP contains the image files. Keep both packages together in the authorized team Drive folder. The image package is not committed to Git.

## Catalog contract

`catalog.json` contains:
- `dataset_id`, `version`, and candidate `status`
- aggregate train/validation/test totals
- category IDs, display labels, full image counts, and a small set of catalog example records
- each example's asset ID, canonical label, split, package-relative image path, source dataset, and usage-rights status

The examples are not the complete image inventory. T07/T08 must consume the full manifests from the metadata package, not infer the dataset from the examples shown in this UI. The UI displays actual image previews only when the host exposes the extracted prepared-data package and configures its base URL.

## Host integration

When a learner confirms a selection, the page dispatches `lubna:dataset-selected` with dataset ID/version, release status, selected asset IDs, and selected asset metadata including package-relative paths. The host must validate IDs against the full approved manifest and enforce classroom authorization. The event is a local browser integration seam; it does not make API calls or persist learner data.

## Release gate

All three source collections currently have unknown reported license terms and are marked `REVIEW_REQUIRED`. Attribution is not confirmed. Do not redistribute the prepared image package or use it in a classroom-facing release until a responsible reviewer verifies source and image-level rights, records attribution and permissions, and approves the relevant assets. Technical validation does not grant usage rights.

## Integration

- T07 consumes the dataset version, labels, splits, provenance, and approved asset paths for model-training experiments.
- T08 consumes the same manifests and validation evidence for data-quality experiments.
- T06 may use approved sample assets after rights and paths are verified.
