import csv
import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
IMPORTER = ROOT / "notebooks/t15_import_hosted_reports.py"
RUNNER = ROOT / "notebooks/t15_evaluate_generation.py"


def sample(module, *, answered, accepted, sensitive):
    return {
        **{key: False for key in module["FLAGS"]},
        "lab": "discover_ai",
        "provider_attempted": True,
        "provider_responded": answered,
        "hosted_response_success": answered,
        "provider_validation_accepted": accepted,
        "served_question": True,
        "skill_aligned": True,
        "difficulty_aligned": True,
        "deterministic_key_verified": True,
        "fallback": not accepted,
        "provider_latency_ms": 1000 if answered else 2000,
        "usage": {"total_tokens": 50, "private": sensitive} if answered else None,
        "public_question": {"student": sensitive},
        "source": sensitive,
        "rejection_or_error": sensitive,
    }


def test_hosted_import_aggregates_json_and_csv_without_private_content(tmp_path):
    module = runpy.run_path(str(IMPORTER))
    marker = "PRIVATE-FIXTURE-DO-NOT-COPY"
    successful = sample(module, answered=True, accepted=True, sensitive=marker)
    failed = sample(module, answered=False, accepted=False, sensitive=marker)
    a = tmp_path / "private-v1.json"
    a.write_text(
        json.dumps(
            {
                "version": "v1",
                "mode": "hosted",
                "samples": [successful, failed],
                "api_key": marker,
            }
        ),
        encoding="utf-8",
    )
    b = tmp_path / "private-v2.csv"
    with b.open("w", newline="", encoding="utf-8") as out:
        writer = csv.DictWriter(out, fieldnames=list(successful))
        writer.writeheader()
        writer.writerow({**successful, "usage": json.dumps(successful["usage"])})
    target = tmp_path / "shareable"
    result = subprocess.run(
        [
            sys.executable,
            str(IMPORTER),
            "--v1",
            str(a),
            "--v2",
            str(b),
            "--output-dir",
            str(target),
        ],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert marker not in result.stdout + result.stderr
    outputs = sorted(target.iterdir())
    assert [p.name for p in outputs] == ["hosted.csv", "hosted.json"]
    assert all(marker not in file.read_text(encoding="utf-8-sig") for file in outputs)
    v1 = json.loads((target / "hosted.json").read_text())["versions"]["v1"]
    assert (v1["requests"], v1["provider_responses"], v1["accepted_proposals"]) == (
        2,
        1,
        1,
    )
    assert v1["fallbacks"] == 1 and v1["verified_keys"] == 2
    assert v1["reported_tokens"] == 50 and v1["median_provider_latency_ms"] == 1500


def test_import_rejects_mock_and_inconsistent_metrics(tmp_path):
    module = runpy.run_path(str(IMPORTER))
    in_path = tmp_path / "mock.json"
    in_path.write_text('{"version":"v1","mode":"mock","samples":[]}')
    with pytest.raises(ValueError):
        module["load_rows"](in_path, "v1")
    row = sample(module, answered=False, accepted=True, sensitive="private")
    with pytest.raises(ValueError):
        module["project"](row)


def test_comparison_normalizes_old_and_new_acceptance_labels(tmp_path):
    runner = runpy.run_path(str(RUNNER))
    common = {"mode": "mock", "sample_size": 5, "rates_usd_per_million": None}
    (tmp_path / "v1.json").write_text(
        json.dumps(
            {
                **common,
                "summary": {
                    "validated_question_rate": 0.8,
                    "validation_acceptance_rate_per_response": 1,
                },
            }
        )
    )
    (tmp_path / "v2.json").write_text(
        json.dumps(
            {
                **common,
                "summary": {
                    "accepted_proposals_per_request": 1,
                    "validation_acceptance_rate_per_response": 1,
                },
            }
        )
    )
    rows = {row["metric"]: row for row in runner["compare"](tmp_path)}
    assert rows["accepted_proposals_per_request"]["v1"] == 0.8
    assert rows["accepted_proposals_per_request"]["v2"] == 1
    assert rows["validation_acceptance_rate_per_response"]["v1"] == 1
    assert "validated_question_rate" not in rows
