# T05 source-license and classroom-use policy

## Decision

For the LUBNA educational MVP and classroom demonstration, T05 may use the selected images under the licenses published by the three pinned source datasets. A separate permission request to each dataset publisher is not a project blocker when LUBNA follows the source license terms.

This is a source-license-based project decision, not a claim that LUBNA has independently audited the copyright chain for every upstream image. The source-published license declaration is the basis recorded in the per-asset licensing manifest.

## Pinned sources and obligations

| T05 source | Pinned revision | Source-declared license | Attribution and conditions |
|---|---|---|---|
| Fruits-360 | `f0f029370699ac3317e66d09878cf537af67a3ae` | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | Credit Mihai Oltean, link the license, identify LUBNA's RGB/JPEG preparation changes, and keep distributed adaptations under CC BY-SA 4.0. |
| Rapidata Animals-10 | `6f5ed536105b1cc2492e113f34983ee4ef6fb9a5` | [GPL-2.0](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) | Credit original Animals-10 author Alessio Corrado and Rapidata curator @canwiper / Rapidata. Preserve the source-declared GPL-2.0 terms and comply with its applicable conditions when redistributing copies or adaptations. |
| Sports-Balls | `720aadfeda003595c163ba354a8c9518917e962d` | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | CC0 dedicates the work to the public domain to the extent permitted by law. LUBNA retains source attribution as good provenance practice. |

The licenses are not collapsed into one license for the combined dataset. Each asset inherits the license of its own source dataset.

## Per-asset implementation

The generated `manifests/licensing_manifest.csv` is the authoritative rights record and must contain one row for every `asset_id`, including:

- `source_dataset` and `source_repository`
- `source_license` and `license_url`
- `attribution` and `license_obligations`
- `usage_rights_status=SOURCE_LICENSE_DECLARED`
- `approved_for_classroom_use=true`

The immutable dataset manifest remains the identity and split record. Its historical rights-placeholder columns are not authoritative; consumers resolve asset rights from the separate licensing manifest and verify exact one-to-one asset coverage.

## What remains gated

`classroom_release_ready=false` remains a separate product rollout control. It is not a statement that the source licenses are missing. The application is not declared production-ready until private hosting, authenticated student integration, privacy, accessibility, camera-off parity, and T18 acceptance are complete.

For public redistribution of the prepared dataset or model package, preserve the per-source notices and license obligations. Do not describe the combined collection as CC0 or as being under one blanket license.

## Source references

- [Fruits-360 source repository and license](https://github.com/fruits-360/fruits-360-3-body-problem)
- [Rapidata Animals-10 dataset card](https://huggingface.co/datasets/Rapidata/Animals-10)
- [Sports-Balls dataset card](https://huggingface.co/datasets/AIOmarRehan/Sports-Balls)
- [CC BY-SA 4.0 deed](https://creativecommons.org/licenses/by-sa/4.0/)
- [CC0 1.0 deed](https://creativecommons.org/publicdomain/zero/1.0/)
- [GNU GPL version 2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html)
