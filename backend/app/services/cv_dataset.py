"""Validate T07 selections against the immutable T05 V2 candidate manifest.

This module deliberately reads the generated workspace, not a Google Drive path
or the small preview catalog committed by T05.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

DATASET_ID = "lubna-interest-collections"
DATASET_VERSION = "2.0.0-candidate"
MANIFEST_SHA256 = "fd527b7a49a5fdf54f1239e54a1758790e2f0f01a982fe5a6afe23166e70e57e"
IMAGES_PER_CLASS = 10
_REQUIRED_COLUMNS = {
    "asset_id",
    "category_id",
    "class_name",
    "split",
    "prepared_image_path",
    "sha256",
    "dataset_id",
    "dataset_version",
    "usage_rights_status",
    "approved_for_classroom_use",
}


class DatasetContractError(ValueError):
    """The prepared T05 workspace does not match its pinned contract."""


@dataclass(frozen=True)
class CVSelection:
    dataset_id: str
    dataset_version: str
    manifest_sha256: str
    category_id: str
    classes: tuple[str, ...]
    selected_asset_ids: tuple[str, ...]
    training_records: tuple[dict[str, str], ...]
    validation_records: tuple[dict[str, str], ...]
    test_records: tuple[dict[str, str], ...]
    split_hashes: dict[str, str]
    selection_mode: str
    training_class_counts: dict[str, int]


def hash_asset_ids(asset_ids: list[str] | tuple[str, ...]) -> str:
    payload = "\n".join(sorted(asset_ids)).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _is_false(value: Any) -> bool:
    return value is False or str(value).strip().lower() in {"false", "0", "no"}


def _is_true(value: Any) -> bool:
    return value is True or str(value).strip().lower() in {"true", "1", "yes"}


class DatasetRegistry:
    """Read and validate the generated T05 V2 workspace."""

    def __init__(self, root: Path | str):
        self.root = Path(root).expanduser().resolve()
        self.contract_path = self.root / "manifests" / "dataset_contract.json"
        self.manifest_path: Path
        self.contract: dict[str, Any]
        self.manifest_sha256: str
        self.rows: list[dict[str, str]]
        self.by_id: dict[str, dict[str, str]]
        self._load()

    def _load(self) -> None:
        if not self.contract_path.is_file():
            raise DatasetContractError("T05 dataset contract is unavailable.")
        try:
            self.contract = json.loads(self.contract_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            raise DatasetContractError("T05 dataset contract cannot be read.") from None

        contract = self.contract
        if (
            contract.get("dataset_id") != DATASET_ID
            or contract.get("dataset_version") != DATASET_VERSION
            or contract.get("dataset_manifest_sha256") != MANIFEST_SHA256
            or contract.get("classroom_release_ready") is not False
            or contract.get("status") != "candidate"
        ):
            raise DatasetContractError("T05 candidate identity does not match T07.")

        relative_manifest = contract.get("manifests", {}).get("dataset")
        if relative_manifest != "manifests/dataset_manifest.csv":
            raise DatasetContractError("Unexpected T05 manifest location.")
        self.manifest_path = (self.root / relative_manifest).resolve()
        if (
            not self.manifest_path.is_relative_to(self.root)
            or not self.manifest_path.is_file()
        ):
            raise DatasetContractError("T05 dataset manifest is unavailable.")

        raw = self.manifest_path.read_bytes()
        self.manifest_sha256 = hashlib.sha256(raw).hexdigest()
        if self.manifest_sha256 != MANIFEST_SHA256:
            raise DatasetContractError("T05 manifest checksum mismatch.")

        try:
            self.rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
        except (UnicodeDecodeError, csv.Error):
            raise DatasetContractError("T05 manifest is not valid UTF-8 CSV.") from None
        if not self.rows:
            raise DatasetContractError("T05 manifest is empty.")
        if not _REQUIRED_COLUMNS.issubset(self.rows[0]):
            raise DatasetContractError("T05 manifest is missing required columns.")

        ids = [row["asset_id"] for row in self.rows]
        if len(ids) != len(set(ids)) or any(
            len(asset_id) != 24
            or any(char not in "0123456789abcdef" for char in asset_id)
            for asset_id in ids
        ):
            raise DatasetContractError(
                "T05 asset identifiers are invalid or duplicated."
            )

        if len(self.rows) != contract.get("total_images"):
            raise DatasetContractError("T05 image count does not match its contract.")
        self.by_id = {row["asset_id"]: row for row in self.rows}

        split_counts = {
            split: sum(row["split"] == split for row in self.rows)
            for split in ("train", "validation", "test")
        }
        if split_counts != contract.get("split_counts"):
            raise DatasetContractError("T05 split counts do not match its contract.")

        for split in ("train", "validation", "test"):
            ids_for_split = [
                row["asset_id"] for row in self.rows if row["split"] == split
            ]
            expected = contract.get("split_identifiers", {}).get(split, {})
            if expected.get("asset_count") != len(ids_for_split) or expected.get(
                "asset_ids_sha256"
            ) != hash_asset_ids(ids_for_split):
                raise DatasetContractError(f"T05 {split} identity mismatch.")

        expected_classes = contract.get("class_counts", {})
        actual_classes: dict[str, int] = {}
        for row in self.rows:
            actual_classes[row["class_name"]] = (
                actual_classes.get(row["class_name"], 0) + 1
            )
        if actual_classes != expected_classes:
            raise DatasetContractError("T05 class counts do not match its contract.")

        for row in self.rows:
            if (
                row["dataset_id"] != DATASET_ID
                or row["dataset_version"] != DATASET_VERSION
            ):
                raise DatasetContractError("T05 row has a mismatched dataset identity.")
            if not _is_false(row["approved_for_classroom_use"]):
                raise DatasetContractError(
                    "T05 candidate unexpectedly changed release policy."
                )

        self._apply_source_licenses()

    def _apply_source_licenses(self) -> None:
        """Check the source declarations while retaining candidate release gates."""
        policy = self.contract.get("licensing_policy")
        if policy is None:
            # Earlier pinned research packages can have unresolved license metadata.
            return
        licensing_file = self.contract.get("manifests", {}).get("licensing")
        if (
            not isinstance(policy, dict)
            or licensing_file != "manifests/licensing_manifest.csv"
            or policy.get("authoritative_manifest") != licensing_file
            or policy.get("status") != "SOURCE_LICENSE_DECLARED"
            or policy.get("approved_for_classroom_use") is not True
        ):
            raise DatasetContractError("Unexpected T05 licensing manifest location.")
        path = (self.root / licensing_file).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise DatasetContractError("T05 licensing manifest is unavailable.")
        try:
            with path.open(newline="", encoding="utf-8") as stream:
                records = list(csv.DictReader(stream))
        except (OSError, UnicodeError, csv.Error):
            raise DatasetContractError("T05 licensing manifest cannot be read.") from None

        by_id = {record.get("asset_id"): record for record in records}
        if len(by_id) != len(records) or by_id.keys() != self.by_id.keys():
            raise DatasetContractError("T05 licensing manifest does not cover the exact asset inventory.")

        sources = self.contract.get("sources", {})
        fields = ("source_license", "license_url", "attribution", "license_obligations")
        for row in self.rows:
            record = by_id[row["asset_id"]]
            source = sources.get(row.get("source_dataset"))
            if not isinstance(source, dict):
                raise DatasetContractError("T05 source license policy is missing.")
            for field in fields:
                if not source.get(field) or record.get(field) != source[field]:
                    raise DatasetContractError(f"T05 source license metadata mismatch: {field}.")
            repository = row.get("source_repository")
            if (
                not repository
                or record.get("source_dataset") != row.get("source_dataset")
                or record.get("source_repository") != repository
                or source.get("repository") != repository
            ):
                raise DatasetContractError("T05 licensing source repository mismatch.")
            if record.get("usage_rights_status") != "SOURCE_LICENSE_DECLARED" or not _is_true(
                record.get("approved_for_classroom_use")
            ):
                raise DatasetContractError("T05 source-license terms are not resolved.")
            row.update({field: record[field] for field in fields})
            row["usage_rights_status"] = record["usage_rights_status"]
            row["source_license_allows_classroom_use"] = record["approved_for_classroom_use"]

    def validate_selection(
        self,
        *,
        dataset_id: str,
        dataset_version: str,
        manifest_sha256: str,
        category_id: str,
        selected_asset_ids: list[str],
        selection_mode: str = "balanced",
    ) -> CVSelection:
        if (
            dataset_id != DATASET_ID
            or dataset_version != DATASET_VERSION
            or manifest_sha256 != self.manifest_sha256
        ):
            raise DatasetContractError("Requested T05 dataset identity is not current.")

        categories = self.contract.get("categories", {})
        classes = categories.get(category_id)
        if not isinstance(classes, list) or len(classes) < 2:
            raise DatasetContractError("Unknown or unsupported T05 category.")
        if selection_mode not in {"balanced", "class_balance_experiment"}:
            raise DatasetContractError("Unknown T07 training selection mode.")
        if len(selected_asset_ids) > 40:
            raise DatasetContractError("A training run may select at most 40 images.")
        if len(selected_asset_ids) != len(set(selected_asset_ids)):
            raise DatasetContractError("Duplicate selected asset identifiers.")

        selected: list[dict[str, str]] = []
        counts = {class_name: 0 for class_name in classes}
        for asset_id in selected_asset_ids:
            row = self.by_id.get(asset_id)
            if row is None:
                raise DatasetContractError("Unknown T05 asset identifier.")
            if row["split"] != "train":
                raise DatasetContractError(
                    "Validation and test assets cannot be trained on."
                )
            if row["category_id"] != category_id or row["class_name"] not in counts:
                raise DatasetContractError(
                    "Selected assets must belong to one category."
                )
            counts[row["class_name"]] += 1
            selected.append(row)

        if selection_mode == "balanced":
            if any(count != IMAGES_PER_CLASS for count in counts.values()):
                raise DatasetContractError(
                    f"Select exactly {IMAGES_PER_CLASS} training images per class."
                )
        else:
            if any(count < 1 or count > 20 for count in counts.values()):
                raise DatasetContractError(
                    "Class-balance experiments require 1 to 20 distinct training images per class."
                )
            if len(set(counts.values())) == 1:
                raise DatasetContractError(
                    "A class-balance experiment must use unequal class counts."
                )

        category_rows = [row for row in self.rows if row["category_id"] == category_id]
        validation = sorted(
            (row for row in category_rows if row["split"] == "validation"),
            key=lambda row: row["asset_id"],
        )
        test = sorted(
            (row for row in category_rows if row["split"] == "test"),
            key=lambda row: row["asset_id"],
        )
        if not validation or not test:
            raise DatasetContractError(
                "Category evaluation partitions are unavailable."
            )

        selected_ids = tuple(sorted(selected_asset_ids))
        validation_ids = [row["asset_id"] for row in validation]
        test_ids = [row["asset_id"] for row in test]
        if set(selected_ids) & (set(validation_ids) | set(test_ids)):
            raise DatasetContractError("Evaluation split leakage detected.")

        return CVSelection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=self.manifest_sha256,
            category_id=category_id,
            classes=tuple(classes),
            selected_asset_ids=selected_ids,
            training_records=tuple(sorted(selected, key=lambda row: row["asset_id"])),
            validation_records=tuple(validation),
            test_records=tuple(test),
            split_hashes={
                "training_selected": hash_asset_ids(selected_ids),
                "validation": hash_asset_ids(validation_ids),
                "test": hash_asset_ids(test_ids),
            },
            selection_mode=selection_mode,
            training_class_counts=dict(counts),
        )

    def asset_relative_path(self, record: dict[str, str]) -> str:
        split = record["split"]
        expected = (
            f"data/splits/{split}/{record['class_name']}/{record['asset_id']}.jpg"
        )
        if record["prepared_image_path"] != expected:
            raise DatasetContractError(
                "T05 image path does not match its asset identity."
            )
        return expected

    def resolve_asset(self, record: dict[str, str]) -> Path:
        path = (self.root / self.asset_relative_path(record)).resolve()
        if not path.is_relative_to(self.root) or not path.is_file():
            raise DatasetContractError("A required T05 image is missing.")
        return path

    def verify_asset(self, record: dict[str, str]) -> Path:
        path = self.resolve_asset(record)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != record["sha256"]:
            raise DatasetContractError("T05 prepared image checksum mismatch.")
        return path
