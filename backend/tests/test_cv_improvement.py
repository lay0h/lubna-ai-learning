from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.database.cv_training import CVTrainingRun
from app.services.cv_improvement import CVComparisonError, compare_run_records


def _run(
    *,
    selected,
    accuracy=0.7,
    macro_f1=0.68,
    test_hash="b" * 64,
    class_counts=None,
    selection_mode="balanced",
):
    run_id = uuid4()
    return CVTrainingRun(
        id=run_id,
        school_id=uuid4(),
        classroom_id=uuid4(),
        membership_id=uuid4(),
        dataset_id="lubna-interest-collections",
        dataset_version="2.0.0-candidate",
        selection_mode=selection_mode,
        manifest_sha256="a" * 64,
        category_id="animals",
        selected_asset_ids=selected,
        split_hashes={"validation": "c" * 64, "test": test_hash},
        model_id=f"t07-animals-{run_id}",
        model_sha256="d" * 64,
        status="completed",
        stage="completed",
        progress=100,
        result={
            "model_config": {"backbone": "MobileNetV2"},
            "preprocessing": {"image_size": [224, 224]},
            "evaluation_config": {
                "protocol": "t05-fixed-splits-v1",
                "metric_names": ["accuracy", "macro_f1"],
                "test_is_held_out": True,
            },
            "training_class_counts": class_counts or {"cat": 10, "dog": 10},
            "metrics": {"test": {"accuracy": accuracy, "macro_f1": macro_f1}},
            "test_evaluated": True,
            "test_split_sha256": test_hash,
        },
        created_at=datetime.now(UTC),
    )


def test_comparison_requires_distinct_completed_runs():
    run = _run(selected=["a"])
    with pytest.raises(CVComparisonError):
        compare_run_records(run, run)
    other = _run(selected=["b"])
    other.status = "running"
    with pytest.raises(CVComparisonError):
        compare_run_records(run, other)


def test_fixed_evaluation_and_provenance_produce_metric_deltas():
    before = _run(selected=["a", "b"], accuracy=0.70, macro_f1=0.65)
    after = _run(selected=["a", "c"], accuracy=0.75, macro_f1=0.63)
    after.school_id, after.classroom_id, after.membership_id = (
        before.school_id,
        before.classroom_id,
        before.membership_id,
    )
    result = compare_run_records(before, after)
    assert result["comparable"] is True
    assert result["metrics"]["accuracy"]["delta"] == 0.05
    assert result["metrics"]["accuracy"]["status"] == "higher"
    assert result["metrics"]["macro_f1"]["delta"] == -0.02
    assert result["training_data_change"]["added_asset_ids"] == ["c"]
    assert result["training_data_change"]["removed_asset_ids"] == ["b"]
    assert result["student_mastery_emitted"] is False


def test_class_balance_comparison_requires_a_real_distribution_change():
    before = _run(selected=["a", "b"], class_counts={"cat": 10, "dog": 10})
    after = _run(
        selected=["a", "c"],
        class_counts={"cat": 10, "dog": 9},
        selection_mode="class_balance_experiment",
    )
    result = compare_run_records(before, after, change_type="class_balance")
    assert result["comparable"] is True
    assert result["training_data_change"]["v1_class_counts"] == {"cat": 10, "dog": 10}
    assert result["training_data_change"]["v2_class_counts"] == {"cat": 10, "dog": 9}

    unchanged = _run(selected=["a", "c"], class_counts={"cat": 10, "dog": 10})
    invalid = compare_run_records(before, unchanged, change_type="class_balance")
    assert invalid["comparable"] is False
    assert "class_balance_distribution_not_changed" in invalid["comparison_reasons"]


def test_data_quality_comparison_rejects_a_changed_class_distribution():
    before = _run(selected=["a", "b"], class_counts={"cat": 10, "dog": 10})
    after = _run(selected=["a", "c"], class_counts={"cat": 10, "dog": 9})
    result = compare_run_records(before, after, change_type="data_quality_improvement")
    assert result["comparable"] is False
    assert (
        "class_distribution_changed_for_data_quality_comparison"
        in result["comparison_reasons"]
    )


def test_changed_test_split_is_not_reported_as_improvement():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"], test_hash="e" * 64)
    result = compare_run_records(before, after)
    assert result["comparable"] is False
    assert "test_split_mismatch" in result["comparison_reasons"]
    assert result["metrics"]["accuracy"]["delta"] is None
    assert result["metrics"]["accuracy"]["status"] == "not_comparable"


def test_missing_metrics_are_explicit_not_zero():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"], accuracy=None)
    result = compare_run_records(before, after)
    assert result["comparable"] is True
    assert result["metrics"]["accuracy"]["v2"] is None
    assert result["metrics"]["accuracy"]["delta"] is None
    assert "accuracy" in result["missing_metrics"]


def test_different_model_configuration_is_not_comparable():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"])
    after.result["model_config"] = {"backbone": "Other"}
    result = compare_run_records(before, after)
    assert result["comparable"] is False
    assert "model_config_mismatch" in result["comparison_reasons"]


def test_missing_or_invalid_split_fingerprints_are_not_comparable():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"])
    before.split_hashes = {"validation": None, "test": "b" * 64}
    result = compare_run_records(before, after)
    assert result["comparable"] is False
    assert (
        "v1_validation_fingerprint_missing_or_invalid" in result["comparison_reasons"]
    )
    assert result["metrics"]["accuracy"]["delta"] is None


def test_missing_model_or_preprocessing_configuration_is_not_comparable():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"])
    before.result["model_config"] = None
    after.result["preprocessing"] = {}
    result = compare_run_records(before, after)
    assert result["comparable"] is False
    assert "v1_model_config_missing" in result["comparison_reasons"]
    assert "v2_preprocessing_missing" in result["comparison_reasons"]
    assert result["metrics"]["macro_f1"]["delta"] is None


def test_changed_validation_split_is_not_reported_as_improvement():
    before = _run(selected=["a", "b"])
    after = _run(selected=["a", "c"])
    after.split_hashes = {**after.split_hashes, "validation": "f" * 64}
    result = compare_run_records(before, after)
    assert result["comparable"] is False
    assert "validation_split_mismatch" in result["comparison_reasons"]
    assert result["metrics"]["accuracy"]["delta"] is None
