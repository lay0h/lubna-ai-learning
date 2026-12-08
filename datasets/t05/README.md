# T05 V2 reproducible dataset

Open `T05_Dataset_Library_V2_Validated.ipynb` from this branch in Colab (CPU) and run all cells. A fresh runtime workspace is generated under /content. No Google Drive, personal storage links, or raw image archives are required in Git. Public source revisions and package versions are pinned. The notebook stops if the manifest SHA-256 or split identities differ from the reference, and verifies the published license declaration at each pinned source revision before building the per-asset licensing manifest.

Successful completion prints **T05 V2 RUN ALL: PASS** and the workspace path. Use that path as the dataset root in downstream notebooks; do not hard-code another contributor's runtime path. The generated manifests, prepared images and reports are local artifacts, not committed files. Download or transfer them only through a team-authorized mechanism when needed.

This directory contains the reference contract, the original handoff quality report, and the reference environment. The original quality report records the first technical verification; the contributor subsequently reported a successful independent Colab Run all on 2026-12-06 using the exact notebook in this branch. Full deployment integration and a complete manual suitability review remain pending.

## Development-only UI

From the repository root, using the prepared workspace on the same machine:

    python datasets/t05/serve_demo.py --dataset-root /path/to/prepared/workspace

Open http://127.0.0.1:8000. The server generates the full 2,324-image training catalog from the pinned manifest and serves only allowlisted training images. Each served image is checksum-verified. The server is local-only, not the shared application backend and not a classroom deployment. Do not expose it publicly.

Generate a full catalog separately if needed:

    python datasets/t05/serve_demo.py --dataset-root /path/to/prepared/workspace --catalog-out /tmp/t05-catalog.json

The committed UI catalog is a deterministic 80-record preview (8 per class), not the complete inventory. The notebook generates the full authoritative CSV. The preview can be regenerated with --preview-per-class 8. The UI event is a local development seam; downstream code must validate actual selected IDs against the authoritative manifest.

## Dataset Sources & Attribution

T05 V2 uses the following three public dataset sources:

1. **Fruits-360** — Author: Mihai Oltean. Source: [fruits-360/fruits-360-3-body-problem](https://github.com/fruits-360/fruits-360-3-body-problem). License: [Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)](https://creativecommons.org/licenses/by-sa/4.0/).
2. **Animals-10** — Original dataset author: Alessio Corrado. The version used here is the Rapidata-curated dataset (curated by @canwiper; funded by Rapidata). Source: [Rapidata/Animals-10](https://huggingface.co/datasets/Rapidata/Animals-10). License listed by the source: [GNU General Public License v2.0 (GPL-2.0)](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html).
3. **Sports-Balls** — Dataset publisher: [AIOmarRehan](https://huggingface.co/AIOmarRehan). Source: [AIOmarRehan/Sports-Balls](https://huggingface.co/datasets/AIOmarRehan/Sports-Balls). License listed by the source: [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

The author, curator, publisher, and license details above follow the attribution information published with each source. The pinned source license is inherited by every selected asset from that dataset. The generated licensing manifest records the license ID, URL, attribution, obligations, and classroom-use basis for every asset. See the [T05 license compliance policy](../../docs/T05_LICENSE_COMPLIANCE.md).
