# T05 — Interest-Based Dataset Library

## Scope and handoff

T05 provides relevant labeled image collections and training-sample selection, not a separate trained model. The current candidate is `lubna-interest-collections/2.0.0-candidate`, superseding the 1.0.0 candidate. The V2 notebook reconstructs data from pinned public sources in a fresh Colab CPU workspace, without Google Drive. Follow [the dataset instructions](../datasets/t05/README.md). The original V1 history remains in Git.

| Group | Classes | Train | Validation | Test | Total |
|---|---:|---:|---:|---:|---:|
| Fruits | 3 | 1050 | 225 | 225 | 1500 |
| Animals | 3 | 1050 | 225 | 225 | 1500 |
| Sports balls | 4 | 224 | 48 | 48 | 320 |
| Total | 10 | 2324 | 498 | 498 | 3320 |

Fruits and animals have 500 images per class (350/75/75); sports classes have 80 (56/12/12). Source revisions, split identities, paths, and policy are in [dataset_contract.json](../datasets/t05/dataset_contract.json). All prepared images use package-relative JPEG paths.

## Verification evidence

The supplied handoff report records 58,313 target-class source records inspected, 1,578 exact duplicates removed, 3,320 final prepared images verified, zero missing or unexpected images, and zero cross-split perceptual matches at the recorded Hamming threshold of 4. Fruit varieties are isolated across splits, and the selected test set remained fixed during correction. The notebook verifies the exact reference manifest SHA-256 and split IDs. The contributor reported a fresh Colab Run all PASS on 2026-12-06. The four Node tests and Python catalog generation (2,324 train records), corrupt-manifest rejection and local HTTP exclusion/checksum gates were verified against the supplied metadata before this update. These checks do not establish absence of all semantic near-duplicates or manual suitability of every image.

## Integration contracts

- T06 may consume appropriate candidate sample references for internal development; its branch is unchanged.
- T07 consumes the full generated dataset_manifest.csv with dataset ID/version, prepared_image_path, source and prepared checksums, split and asset_id. Training must use exactly the selected train IDs; validation and test IDs are excluded from fitting. Reject mismatched manifests and IDs. The browser event schema remains unchanged.
- T08 reuses the same fixed validation/test identities and model settings when comparing controlled training-data changes. Record parent version and sample changes; improvement is measured, not guaranteed.
- T03/T13/T15: model metrics are experiment evidence, not automatic mastery scores. Shared lesson, authentication and assessment integration requires coordination with the existing branches.
- T18: verify camera-off parity, accessibility, release policy, and cross-track integration before deployment.

## Licensing and remaining release work

The source-declared licenses are mapped to every selected asset in the generated licensing manifest; no separate permission request is a blocker for the educational MVP when the published license terms are followed. See the [T05 license compliance policy](T05_LICENSE_COMPLIANCE.md). The historical rights-placeholder columns in the immutable dataset manifest are superseded by the dedicated licensing manifest.

`classroom_release_ready=false` remains a separate application rollout gate, not a missing-source-license status. The source inventory, full manifests and images are generated at runtime, not stored in Git. The local server is development-only. Private deployment storage, host integration, student-scoped backend checks and end-to-end acceptance remain pending.
