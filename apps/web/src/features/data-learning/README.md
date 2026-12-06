# T05 Dataset Library

This feature is a dependency-free browser prototype for the T05 category and sample selection view. It uses native HTML, CSS, and JavaScript ES modules so it does not introduce a framework decision while the repository architecture still marks the application stack as pending team review.

## Run locally

Serve this directory with any static HTTP server and open `index.html`. The page fetches `catalog.json`; opening the HTML directly as a `file://` URL may block the request.

## Catalog contract

`catalog.json` contains:
- `dataset_id`: stable dataset identifier
- `version`: immutable dataset release identifier
- `status`: candidate or approved
- `categories[]`: category id, display label, image count, and sample records
- `samples[]`: asset_id, label, and optional preview_url

The current catalog is candidate metadata only. Its sample arrays are empty because the T05 metadata ZIP and prepared image package have not been attached to this repository workspace. Do not treat the placeholder counts as an approved release manifest.

## Host integration

When the learner confirms a selection, the page dispatches `lubna:dataset-selected` with:
```json
{
  "dataset_id": "lubna-interest-collections",
  "dataset_version": "1.0.0-candidate",
  "selected_asset_ids": ["asset-id"]
}
```

The embedding activity may listen for this event and pass the selected IDs to its approved Activity Adapter. This prototype does not make API calls, persist student data, or bypass server-side authorization.

## Release gate

Before classroom use, populate the catalog from the verified T05 manifests, supply permitted preview assets, validate provenance/usage rights/labels/splits for every asset, and change the dataset status only after the project owners approve the release.