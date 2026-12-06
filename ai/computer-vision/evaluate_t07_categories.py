#!/usr/bin/env python3
"""Run reproducible held-out T07 evaluations for Fruits and Sports Balls.

Run after the T05 V2 notebook has generated its authoritative workspace:
  PYTHONPATH=backend python ai/computer-vision/evaluate_t07_categories.py \
    --dataset-root /content/lubna-interest-collections \
    --model-dir /content/lubna-t07-evaluation-models \
    --output /content/t07-held-out-evaluation.json

This script is for internal technical evaluation only. The T05 candidate is
not approved for classroom release. It never trains on validation/test assets.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from threading import Event
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.services.cv_dataset import (  # noqa: E402
    DATASET_ID,
    DATASET_VERSION,
    IMAGES_PER_CLASS,
    DatasetRegistry,
    hash_asset_ids,
)
from app.services.cv_model import train_cv_model  # noqa: E402

CATEGORIES = ("fruits", "sports-balls")


def selected_training_ids(registry: DatasetRegistry, category_id: str) -> list[str]:
    classes = registry.contract.get("categories", {}).get(category_id)
    if not isinstance(classes, list) or len(classes) < 2:
        raise ValueError(f"Unsupported category: {category_id}")

    selected: list[str] = []
    for class_name in classes:
        records = sorted(
            (
                row for row in registry.rows
                if row["category_id"] == category_id
                and row["class_name"] == class_name
                and row["split"] == "train"
            ),
            key=lambda row: row["asset_id"],
        )
        if len(records) < IMAGES_PER_CLASS:
            raise ValueError(
                f"{category_id}/{class_name} has fewer than "
                f"{IMAGES_PER_CLASS} training assets."
            )
        selected.extend(row["asset_id"] for row in records[:IMAGES_PER_CLASS])
    return selected


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-root", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--budget-seconds", type=int, default=600)
    args = parser.parse_args()

    dataset_root = args.dataset_root.expanduser().resolve()
    model_dir = args.model_dir.expanduser().resolve()
    output_path = args.output.expanduser().resolve()
    if not dataset_root.is_dir():
        parser.error("--dataset-root must point to the generated T05 workspace.")
    if model_dir == ROOT or ROOT in model_dir.parents:
        parser.error("--model-dir must be outside the repository.")
    if model_dir == dataset_root or dataset_root in model_dir.parents or model_dir in dataset_root.parents:
        parser.error("--model-dir must be separate from the T05 dataset workspace.")
    if output_path == ROOT or ROOT in output_path.parents:
        parser.error("--output must be outside the repository.")
    if args.budget_seconds < 30 or args.budget_seconds > 600:
        parser.error("--budget-seconds must be between 30 and 600.")

    registry = DatasetRegistry(dataset_root)
    if registry.contract.get("classroom_release_ready") is not False:
        parser.error("This internal evaluation expects the unreleased T05 candidate.")
    if registry.contract.get("dataset_id") != DATASET_ID or registry.contract.get("dataset_version") != DATASET_VERSION:
        parser.error("T05 dataset identity does not match the pinned T07 contract.")

    report: dict = {
        "summary_schema_version": "1.0.0",
        "evaluation_protocol": "t05-fixed-splits-v1",
        "dataset_id": DATASET_ID,
        "dataset_version": DATASET_VERSION,
        "manifest_sha256": registry.manifest_sha256,
        "classroom_release_ready": False,
        "results": {},
    }

    for category_id in CATEGORIES:
        selected_ids = selected_training_ids(registry, category_id)
        selection = registry.validate_selection(
            dataset_id=DATASET_ID,
            dataset_version=DATASET_VERSION,
            manifest_sha256=registry.manifest_sha256,
            category_id=category_id,
            selected_asset_ids=selected_ids,
        )
        run_id = uuid4()

        def progress(stage: str, value: int) -> None:
            print(f"[{category_id}] {stage}: {value}%", flush=True)

        result = train_cv_model(
            registry=registry,
            selection=selection,
            run_id=run_id,
            model_dir=model_dir,
            cancel_event=Event(),
            budget_seconds=args.budget_seconds,
            report=progress,
        )
        report["results"][category_id] = {
            "run_id": str(run_id),
            "model_id": result["model_id"],
            "model_sha256": result["model_sha256"],
            "selected_asset_ids": list(selection.selected_asset_ids),
            "selected_asset_ids_sha256": hash_asset_ids(selection.selected_asset_ids),
            "split_hashes": selection.split_hashes,
            "test_split_sha256": result["test_split_sha256"],
            "model_config": result["model_config"],
            "preprocessing": result["preprocessing"],
            "metrics": result["metrics"],
            "test_evaluated": result["test_evaluated"],
            "student_mastery_emitted": False,
            "camera_required": False,
        }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Saved reproducible held-out evaluation: {output_path}")
    print("This report is technical model evidence, not student mastery evidence.")
    print("T05 classroom release remains false.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
