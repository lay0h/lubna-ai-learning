"""Validate or stage the prepared T05 workspace into its private Storage prefix."""

from __future__ import annotations

import argparse
import hashlib
import os
from collections.abc import Iterator
from pathlib import Path
from uuid import UUID

from app.services.cv_cloud_storage import (
    MANIFEST_LIMITS,
    MAX_IMAGE_BYTES,
    CloudCVStorage,
    read_model_artifact,
    validate_licensed_dataset,
)
from app.services.cv_dataset import DatasetContractError, DatasetRegistry


def _read(path: Path, root: Path, limit: int) -> bytes:
    if not path.resolve().is_relative_to(root):
        raise DatasetContractError("The prepared file is outside its workspace.")
    with path.open("rb") as stream:
        data = stream.read(limit + 1)
    if not data or len(data) > limit:
        raise DatasetContractError(
            "A prepared file is empty or exceeds its upload limit."
        )
    return data


def _prepared_files(registry: DatasetRegistry) -> Iterator[tuple[str, bytes, str]]:
    for row in registry.rows:
        relative = registry.asset_relative_path(row)
        payload = _read(registry.resolve_asset(row), registry.root, MAX_IMAGE_BYTES)
        if (
            not payload.startswith(b"\xff\xd8\xff")
            or hashlib.sha256(payload).hexdigest() != row["sha256"]
        ):
            raise DatasetContractError(
                "A prepared JPEG does not match the pinned manifest."
            )
        yield relative, payload, "image/jpeg"


def stage_dataset(root: Path, storage: CloudCVStorage | None = None) -> tuple[int, int]:
    registry = DatasetRegistry(root)
    validate_licensed_dataset(registry)
    manifests = {}
    for relative, limit in MANIFEST_LIMITS.items():
        payload = _read(registry.root / relative, registry.root, limit)
        manifests[relative] = payload
    if (
        hashlib.sha256(manifests["manifests/dataset_manifest.csv"]).hexdigest()
        != registry.manifest_sha256
    ):
        raise DatasetContractError("The prepared dataset changed during validation.")

    # Complete the integrity pass before issuing any upload.
    size = sum(len(payload) for _, payload, _ in _prepared_files(registry))
    if storage is not None:
        storage.verify_private_bucket()
        for relative, payload, media_type in _prepared_files(registry):
            storage.stage_dataset_object(relative, payload, media_type)
        for relative, payload in manifests.items():
            media_type = (
                "application/json" if relative.endswith(".json") else "text/csv"
            )
            storage.stage_dataset_object(relative, payload, media_type)
    return len(registry.rows), size + sum(map(len, manifests.values()))


def _model_spec(value: str) -> tuple[UUID, str]:
    run, separator, digest = value.partition(":")
    if (
        not separator
        or len(digest) != 64
        or any(char not in "0123456789abcdef" for char in digest)
    ):
        raise argparse.ArgumentTypeError("Specify a reviewed model with UUID:SHA256.")
    try:
        return UUID(run), digest
    except ValueError:
        raise argparse.ArgumentTypeError("Expected a training run UUID.") from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset_root", type=Path)
    parser.add_argument(
        "--upload",
        action="store_true",
        help="Upload using the authorized operator identity.",
    )
    parser.add_argument(
        "--model-root",
        type=Path,
        help="Private directory of reviewed synthetic models.",
    )
    parser.add_argument("--model-run", type=_model_spec, action="append", default=[])
    args = parser.parse_args()
    if args.model_root is not None or args.model_run:
        if (
            args.model_root is None
            or not args.model_root.is_absolute()
            or not args.model_run
        ):
            parser.error(
                "Use an absolute --model-root and one or more --model-run values together."
            )
        if len({run for run, _ in args.model_run}) != len(args.model_run):
            parser.error("List each reviewed model run only once.")

    storage = None
    try:
        for run_id, digest in args.model_run:
            read_model_artifact(args.model_root, run_id, digest)
        if args.upload:
            storage = CloudCVStorage(
                os.environ["LUBNA_CV_STORAGE_PROJECT_URL"],
                os.environ["LUBNA_CV_STORAGE_PUBLISHABLE_KEY"],
                os.environ["LUBNA_CV_STORAGE_OPERATOR_EMAIL"],
                os.environ["LUBNA_CV_STORAGE_OPERATOR_PASSWORD"],
                os.environ["LUBNA_CV_STORAGE_BUCKET"],
            )
        count, size = stage_dataset(args.dataset_root, storage)
        if storage is not None:
            for run_id, digest in args.model_run:
                storage.publish_model(args.model_root, run_id, digest)
    except (DatasetContractError, OSError, ValueError, KeyError):
        parser.exit(
            1,
            "T05 staging failed. Verify the prepared workspace and private storage configuration.\n",
        )
    action = "Staged and verified" if args.upload else "Verified without uploading"
    print(f"{action} {count} prepared JPEGs and 3 manifests ({size} bytes).")
    if args.model_run:
        print(f"{action} {len(args.model_run)} reviewed synthetic models.")


if __name__ == "__main__":
    main()
