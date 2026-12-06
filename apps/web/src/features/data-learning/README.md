# T05 Dataset Library — V2 candidate

Arabic RTL, keyboard-accessible standalone browser prototype. No new frontend framework or shared backend changes. The catalog identifies dataset `lubna-interest-collections`, version `2.0.0-candidate`, and the reference manifest SHA-256.

The committed catalog contains 80 real training records (8 per class). The complete catalog of 2,324 training records is generated from the validated notebook workspace, not the preview. Categories and totals describe the entire dataset: 3,320 images, 2,324 train, 498 validation, 498 test.

Run from the repository root with the prepared data on the same machine:

    python datasets/t05/serve_demo.py --dataset-root /path/to/prepared/workspace

See [dataset instructions](../../../../../datasets/t05/README.md). The local server does not expose validation/test assets, manifests or raw directories. Opening the static feature alone can show the metadata preview without available images.

Use topic and class filters, pagination and checkboxes to choose exact training records. Confirmation emits the existing `lubna:dataset-selected` browser event with dataset ID/version, release status, classroom release flag, selected_asset_ids, and selected_assets. The selected IDs are not expanded to entire classes. The T07 host must validate IDs against the full manifest, authenticate and scope learner access, and reject stale versions or evaluation assets. This prototype stores no learner data.

Run `npm test` from this directory (Node 22). Tests cover totals, IDs, release gate, invalid splits and paths, exact selection, and pagination.

Candidate only; classroom release and redistribution approval remain pending. Actual integration with T03/T07/T08 and classroom authorization are not completed here.
