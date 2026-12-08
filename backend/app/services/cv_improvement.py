"""T08 comparison rules for two completed T07 model runs.

Model metrics are technical outcomes only. This module never creates learner
mastery evidence; T15 remains the server-graded evidence producer.
"""

from __future__ import annotations

import math
from typing import Any

METRICS = ("accuracy", "macro_f1")
IDENTITY_FIELDS = (
    "dataset_id",
    "dataset_version",
    "manifest_sha256",
    "category_id",
)


class CVComparisonError(ValueError):
    """A pair of runs cannot form a valid T08 comparison."""


def _metric(result: dict[str, Any], split: str, name: str) -> float | None:
    value = result.get("metrics", {}).get(split, {}).get(name)
    if (
        type(value) not in (int, float)
        or not math.isfinite(value)
        or not 0 <= value <= 1
    ):
        return None
    return float(value)


def compare_run_records(
    v1: Any, v2: Any, *, change_type: str = "data_quality_improvement"
) -> dict[str, Any]:
    """Compare completed runs without implying that V2 must improve."""
    if v1.id == v2.id:
        raise CVComparisonError("Choose two different training runs.")
    if v1.status != "completed" or v2.status != "completed":
        raise CVComparisonError("Both training runs must be completed.")
    if not isinstance(v1.result, dict) or not isinstance(v2.result, dict):
        raise CVComparisonError("Both completed runs must have result summaries.")

    if change_type not in {"class_balance", "data_quality_improvement"}:
        raise CVComparisonError("Unsupported T08 data-change type.")

    before, after = v1.result, v2.result
    reasons: list[str] = []

    before_counts = before.get("training_class_counts")
    after_counts = after.get("training_class_counts")
    if (
        not isinstance(before_counts, dict)
        or not isinstance(after_counts, dict)
        or set(before_counts) != set(after_counts)
        or any(
            type(value) is not int or value < 1
            for value in (*before_counts.values(), *after_counts.values())
        )
    ):
        reasons.append("training_class_counts_missing_or_invalid")
    elif change_type == "class_balance":
        before_balanced = len(set(before_counts.values())) == 1
        after_balanced = len(set(after_counts.values())) == 1
        if before_counts == after_counts or before_balanced == after_balanced:
            reasons.append("class_balance_distribution_not_changed")
        if getattr(v1, "selection_mode", "balanced") == getattr(
            v2, "selection_mode", "balanced"
        ):
            reasons.append("class_balance_selection_mode_not_changed")
    elif before_counts != after_counts:
        reasons.append("class_distribution_changed_for_data_quality_comparison")
    for field in IDENTITY_FIELDS:
        left = getattr(v1, field, None)
        right = getattr(v2, field, None)
        if left != right:
            reasons.append(f"{field}_mismatch")

    left_hashes = v1.split_hashes or {}
    right_hashes = v2.split_hashes or {}
    if before.get("test_split_sha256") != left_hashes.get("test"):
        reasons.append("v1_result_test_fingerprint_mismatch")
    if after.get("test_split_sha256") != right_hashes.get("test"):
        reasons.append("v2_result_test_fingerprint_mismatch")
    for split in ("validation", "test"):
        left_hash = left_hashes.get(split)
        right_hash = right_hashes.get(split)
        if (
            not isinstance(left_hash, str)
            or len(left_hash) != 64
            or any(ch not in "0123456789abcdef" for ch in left_hash)
        ):
            reasons.append(f"v1_{split}_fingerprint_missing_or_invalid")
        if (
            not isinstance(right_hash, str)
            or len(right_hash) != 64
            or any(ch not in "0123456789abcdef" for ch in right_hash)
        ):
            reasons.append(f"v2_{split}_fingerprint_missing_or_invalid")
        if left_hash != right_hash:
            reasons.append(f"{split}_split_mismatch")

    left_config = before.get("model_config")
    right_config = after.get("model_config")
    left_preprocessing = before.get("preprocessing")
    right_preprocessing = after.get("preprocessing")
    if not isinstance(left_config, dict) or not left_config:
        reasons.append("v1_model_config_missing")
    if not isinstance(right_config, dict) or not right_config:
        reasons.append("v2_model_config_missing")
    if left_config != right_config:
        reasons.append("model_config_mismatch")
    if not isinstance(left_preprocessing, dict) or not left_preprocessing:
        reasons.append("v1_preprocessing_missing")
    if not isinstance(right_preprocessing, dict) or not right_preprocessing:
        reasons.append("v2_preprocessing_missing")
    if left_preprocessing != right_preprocessing:
        reasons.append("preprocessing_mismatch")

    left_eval = {
        "protocol": "t05-fixed-splits-v1",
        "metric_names": list(METRICS),
        "test_is_held_out": before.get("test_evaluated") is True,
    }
    right_eval = {
        "protocol": "t05-fixed-splits-v1",
        "metric_names": list(METRICS),
        "test_is_held_out": after.get("test_evaluated") is True,
    }
    if (
        left_eval.get("protocol") != right_eval.get("protocol")
        or left_eval.get("metric_names") != right_eval.get("metric_names")
        or left_eval.get("test_is_held_out") is not True
        or right_eval.get("test_is_held_out") is not True
    ):
        reasons.append("evaluation_protocol_mismatch")

    comparable = not reasons
    metrics: dict[str, Any] = {}
    missing_metrics: list[str] = []
    for name in METRICS:
        left = _metric(before, "test", name)
        right = _metric(after, "test", name)
        if left is None or right is None:
            missing_metrics.append(name)
            metrics[name] = {
                "v1": left,
                "v2": right,
                "delta": None,
                "status": "missing",
            }
        elif not comparable:
            metrics[name] = {
                "v1": left,
                "v2": right,
                "delta": None,
                "status": "not_comparable",
            }
        else:
            delta = round(right - left, 6)
            metrics[name] = {
                "v1": left,
                "v2": right,
                "delta": delta,
                "status": "higher"
                if delta > 0
                else "lower"
                if delta < 0
                else "unchanged",
            }

    before_ids = set(v1.selected_asset_ids or [])
    after_ids = set(v2.selected_asset_ids or [])
    added = sorted(after_ids - before_ids)
    removed = sorted(before_ids - after_ids)
    return {
        "schema_version": "1.0.0",
        "comparable": comparable,
        "comparison_reasons": reasons,
        "v1_run_id": str(v1.id),
        "v2_run_id": str(v2.id),
        "dataset": {
            "dataset_id": v2.dataset_id,
            "dataset_version": v2.dataset_version,
            "manifest_sha256": v2.manifest_sha256,
            "category_id": v2.category_id,
        },
        "evaluation": {
            "protocol": right_eval.get("protocol"),
            "validation_split_sha256": right_hashes.get("validation"),
            "test_split_sha256": right_hashes.get("test"),
            "test_is_held_out": right_eval.get("test_is_held_out") is True,
        },
        "training_data_change": {
            "added_asset_ids": added,
            "removed_asset_ids": removed,
            "changed": bool(added or removed),
            "change_type": change_type,
            "v1_class_counts": before_counts,
            "v2_class_counts": after_counts,
        },
        "metrics": metrics,
        "missing_metrics": missing_metrics,
        "student_mastery_emitted": False,
        "learning_evidence_source": "t15_server_graded_attempt_only",
    }
