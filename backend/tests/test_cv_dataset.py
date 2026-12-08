import csv
import hashlib
import json
from pathlib import Path

import pytest

from app.services.cv_dataset import (
    DATASET_ID,
    DATASET_VERSION,
    DatasetContractError,
    DatasetRegistry,
    hash_asset_ids,
)


def _asset_id(index: int) -> str:
    return f"{index:024x}"


def _write_workspace(root: Path) -> tuple[list[dict[str, str]], list[str]]:
    manifests = root / "manifests"
    manifests.mkdir(parents=True)
    rows = []
    selected = []
    index = 1
    for class_name in ("cat", "dog"):
        for split, count in (("train", 10), ("validation", 1), ("test", 1)):
            for _ in range(count):
                asset_id = _asset_id(index)
                index += 1
                relative = f"data/splits/{split}/{class_name}/{asset_id}.jpg"
                payload = f"image-{asset_id}".encode()
                rows.append({
                    "asset_id": asset_id,
                    "category_id": "animals",
                    "class_name": class_name,
                    "split": split,
                    "prepared_image_path": relative,
                    "sha256": hashlib.sha256(payload).hexdigest(),
                    "dataset_id": DATASET_ID,
                    "dataset_version": DATASET_VERSION,
                    "source_dataset": "animals",
                    "source_repository": "Rapidata/Animals-10",
                    # Legacy fields remain in the immutable dataset manifest;
                    # the dedicated licensing manifest is authoritative.
                    "usage_rights_status": "REVIEW_REQUIRED",
                    "approved_for_classroom_use": "false",
                })
                path = root / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(payload)
                if split == "train":
                    selected.append(asset_id)

    manifest_path = manifests / "dataset_manifest.csv"
    with manifest_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    manifest_sha = hashlib.sha256(manifest_path.read_bytes()).hexdigest()
    split_ids = {
        split: [row["asset_id"] for row in rows if row["split"] == split]
        for split in ("train", "validation", "test")
    }
    contract = {
        "dataset_id": DATASET_ID,
        "dataset_version": DATASET_VERSION,
        "status": "candidate",
        "classroom_release_ready": False,
        "total_images": len(rows),
        "total_classes": 2,
        "categories": {"animals": ["cat", "dog"]},
        "class_counts": {"cat": 12, "dog": 12},
        "split_counts": {"train": 20, "validation": 2, "test": 2},
        "split_identifiers": {
            split: {
                "asset_count": len(ids),
                "asset_ids_sha256": hash_asset_ids(ids),
            }
            for split, ids in split_ids.items()
        },
        "manifests": {
            "dataset": "manifests/dataset_manifest.csv",
            "licensing": "manifests/licensing_manifest.csv",
        },
        "sources": {
            "animals": {
                "repository": "Rapidata/Animals-10",
                "source_license": "GPL-2.0",
                "license_url": "https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
                "attribution": "Original Animals-10 by Alessio Corrado; Rapidata-curated version by @canwiper, funded by Rapidata; source: Rapidata/Animals-10.",
                "license_obligations": "For redistributed copies or adaptations, retain the GPL-2.0 terms and notices and comply with the source-declared GPL-2.0 distribution conditions.",
            }
        },
        "dataset_manifest_sha256": manifest_sha,
    }
    licensing_rows = []
    for row in rows:
        licensing_rows.append({
            "asset_id": row["asset_id"],
            "source_dataset": "animals",
            "source_repository": "Rapidata/Animals-10",
            "source_license": "GPL-2.0",
            "license_url": "https://www.gnu.org/licenses/old-licenses/gpl-2.0.html",
            "attribution": "Original Animals-10 by Alessio Corrado; Rapidata-curated version by @canwiper, funded by Rapidata; source: Rapidata/Animals-10.",
            "license_obligations": "For redistributed copies or adaptations, retain the GPL-2.0 terms and notices and comply with the source-declared GPL-2.0 distribution conditions.",
            "usage_rights_status": "SOURCE_LICENSE_DECLARED",
            "approved_for_classroom_use": "true",
        })
    with (manifests / "licensing_manifest.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(licensing_rows[0]))
        writer.writeheader()
        writer.writerows(licensing_rows)
    (manifests / "dataset_contract.json").write_text(
        json.dumps(contract), encoding="utf-8"
    )
    return rows, selected


def _registry(root: Path, monkeypatch):
    import app.services.cv_dataset as module

    rows, selected = _write_workspace(root)
    manifest = root / "manifests" / "dataset_manifest.csv"
    monkeypatch.setattr(
        module, "MANIFEST_SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    return DatasetRegistry(root), selected, rows


def test_validates_t05_selection_and_fixed_evaluation_splits(tmp_path, monkeypatch):
    registry, selected, _rows = _registry(tmp_path, monkeypatch)
    result = registry.validate_selection(
        dataset_id=DATASET_ID,
        dataset_version=DATASET_VERSION,
        manifest_sha256=registry.manifest_sha256,
        category_id="animals",
        selected_asset_ids=selected,
    )
    assert result.classes == ("cat", "dog")
    assert len(result.training_records) == 20
    assert len(result.validation_records) == 2
    assert len(result.test_records) == 2
    assert set(result.selected_asset_ids).isdisjoint(
        row["asset_id"] for row in result.validation_records + result.test_records
    )
    assert result.split_hashes["training_selected"] == hash_asset_ids(selected)
    assert all(row["usage_rights_status"] == "SOURCE_LICENSE_DECLARED" for row in result.training_records)
    assert all(row["approved_for_classroom_use"] == "true" for row in result.training_records)
    assert all(row["source_license"] == "GPL-2.0" for row in result.training_records)


def test_rejects_missing_or_unapproved_source_license_record(tmp_path, monkeypatch):
    _rows, _selected = _write_workspace(tmp_path)
    licensing_path = tmp_path / "manifests" / "licensing_manifest.csv"
    with licensing_path.open(newline="", encoding="utf-8") as stream:
        license_rows = list(csv.DictReader(stream))
    license_rows[0]["approved_for_classroom_use"] = "false"
    with licensing_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(license_rows[0]))
        writer.writeheader()
        writer.writerows(license_rows)

    import app.services.cv_dataset as module
    manifest = tmp_path / "manifests" / "dataset_manifest.csv"
    monkeypatch.setattr(
        module, "MANIFEST_SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    with pytest.raises(DatasetContractError, match="source-license terms are not resolved"):
        DatasetRegistry(tmp_path)


def test_rejects_incomplete_source_license_manifest(tmp_path, monkeypatch):
    _rows, _selected = _write_workspace(tmp_path)
    licensing_path = tmp_path / "manifests" / "licensing_manifest.csv"
    with licensing_path.open(newline="", encoding="utf-8") as stream:
        license_rows = list(csv.DictReader(stream))
    license_rows.pop()
    with licensing_path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(license_rows[0]))
        writer.writeheader()
        writer.writerows(license_rows)

    import app.services.cv_dataset as module
    manifest = tmp_path / "manifests" / "dataset_manifest.csv"
    monkeypatch.setattr(
        module, "MANIFEST_SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    with pytest.raises(DatasetContractError, match="does not cover the exact asset inventory"):
        DatasetRegistry(tmp_path)


def test_class_balance_experiment_accepts_unequal_train_counts_and_keeps_fixed_splits(tmp_path, monkeypatch):
    registry, selected, _rows = _registry(tmp_path, monkeypatch)
    result = registry.validate_selection(
        dataset_id=DATASET_ID,
        dataset_version=DATASET_VERSION,
        manifest_sha256=registry.manifest_sha256,
        category_id="animals",
        selected_asset_ids=selected[:-1],
        selection_mode="class_balance_experiment",
    )
    assert result.selection_mode == "class_balance_experiment"
    assert result.training_class_counts == {"cat": 10, "dog": 9}
    assert len(result.validation_records) == 2
    assert len(result.test_records) == 2
    with pytest.raises(DatasetContractError, match="exactly 10"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=selected[:-1],
        )


def test_class_balance_experiment_rejects_equal_counts(tmp_path, monkeypatch):
    registry, selected, _rows = _registry(tmp_path, monkeypatch)
    with pytest.raises(DatasetContractError, match="unequal class counts"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=selected,
            selection_mode="class_balance_experiment",
        )


def test_rejects_evaluation_leakage_and_duplicate_selection(tmp_path, monkeypatch):
    registry, selected, rows = _registry(tmp_path, monkeypatch)
    validation_id = next(row["asset_id"] for row in rows if row["split"] == "validation")
    with pytest.raises(DatasetContractError, match="cannot be trained"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=[*selected[:-1], validation_id],
        )
    with pytest.raises(DatasetContractError, match="Duplicate"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=[*selected[:-1], selected[0]],
        )


def test_rejects_wrong_sample_count_and_unknown_assets(tmp_path, monkeypatch):
    registry, selected, _rows = _registry(tmp_path, monkeypatch)
    with pytest.raises(DatasetContractError, match="exactly 10"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=selected[:-1],
        )
    with pytest.raises(DatasetContractError, match="Unknown"):
        registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id="animals",
            selected_asset_ids=[*selected[:-1], "f" * 24],
        )


def test_verifies_asset_path_and_bytes(tmp_path, monkeypatch):
    registry, selected, rows = _registry(tmp_path, monkeypatch)
    record = next(row for row in rows if row["asset_id"] == selected[0])
    path = registry.verify_asset(record)
    assert path.is_file()
    path.write_bytes(b"tampered")
    with pytest.raises(DatasetContractError, match="checksum"):
        registry.verify_asset(record)


def test_rejects_manifest_checksum_mismatch(tmp_path, monkeypatch):
    _write_workspace(tmp_path)
    manifest = tmp_path / "manifests" / "dataset_manifest.csv"
    import app.services.cv_dataset as module

    monkeypatch.setattr(
        module, "MANIFEST_SHA256", hashlib.sha256(manifest.read_bytes()).hexdigest()
    )
    manifest.write_text(manifest.read_text() + "\n", encoding="utf-8")
    with pytest.raises(DatasetContractError, match="checksum"):
        DatasetRegistry(tmp_path)
