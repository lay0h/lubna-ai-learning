#!/usr/bin/env python3
"""Run real, authenticated T07 V1/V2 training and persist a T08 comparison.

This script is intended for an isolated GitHub Actions PostgreSQL service or
another disposable loopback test environment. It uses a synthetic student and
the pinned T05 candidate only. It never enables classroom release.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from app.config import LOOPBACK_HOSTS, TEAM_TESTING_DATABASE_PREFIX, TEAM_TESTING_SCHOOL_SLUG
from app.database.connection import create_session_factory, verify_team_testing_runtime
from app.database.cv_comparisons import CVRunComparison
from app.database.cv_training import CVTrainingRun, bind_cv_membership
from app.services.cv_dataset import DATASET_ID, DATASET_VERSION, DatasetRegistry

BASE_URL = os.environ.get("LUBNA_CV_ACCEPTANCE_BASE_URL", "http://127.0.0.1:8765")
SCHOOL_SLUG = TEAM_TESTING_SCHOOL_SLUG
STUDENT_PASSWORD = os.environ["LUBNA_CV_TEST_STUDENT_PASSWORD"]
DATASET_ROOT = Path(os.environ["LUBNA_CV_DATASET_ROOT"]).resolve()
MODEL_ROOT = Path(os.environ["LUBNA_CV_MODEL_DIR"]).resolve()
EVIDENCE_PATH = Path(
    os.environ.get(
        "LUBNA_CV_EVIDENCE_PATH",
        str(Path(os.environ.get("GITHUB_WORKSPACE", ".")) / "real-cv-acceptance-evidence.json"),
    )
).resolve()


def request_json(method: str, path: str, *, payload: dict | None = None, token: str | None = None) -> dict:
    headers = {"Accept": "application/json"}
    body = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        body = json.dumps(payload).encode("utf-8")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = Request(f"{BASE_URL}{path}", data=body, headers=headers, method=method)
    try:
        with urlopen(request, timeout=90) as response:
            raw = response.read()
            return json.loads(raw.decode("utf-8")) if raw else {}
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"{method} {path} returned HTTP {exc.code}: {detail}") from None
    except URLError as exc:
        raise RuntimeError(f"{method} {path} could not reach the local LUBNA API: {exc.reason}") from None


def wait_for_run(run_id: str, token: str, timeout_seconds: int = 720) -> dict:
    deadline = time.monotonic() + timeout_seconds
    last: dict | None = None
    while time.monotonic() < deadline:
        last = request_json(
            "GET",
            f"/v1/schools/{SCHOOL_SLUG}/cv/runs/{run_id}",
            token=token,
        )
        status = last.get("status")
        print(f"Run {run_id}: {status} / {last.get('stage')} / {last.get('progress')}%", flush=True)
        if status == "completed":
            return last
        if status in {"failed", "cancelled"}:
            raise RuntimeError(f"Training run {run_id} ended as {status}: {last.get('error')}")
        time.sleep(2)
    raise TimeoutError(f"Training run {run_id} did not complete in time; last state={last}")


def run_training(token: str, catalog: dict, counts: dict[str, int], selection_mode: str) -> tuple[dict, dict]:
    classes = {entry["class_name"]: entry for entry in catalog["classes"]}
    selected: list[str] = []
    for class_name, count in counts.items():
        available = [asset["asset_id"] for asset in classes[class_name]["assets"]]
        if len(available) < count:
            raise RuntimeError(f"Catalog has only {len(available)} {class_name} assets; expected {count}.")
        selected.extend(available[:count])

    payload = {
        "dataset_id": catalog["dataset_id"],
        "dataset_version": catalog["dataset_version"],
        "manifest_sha256": catalog["manifest_sha256"],
        "category_id": "fruits",
        "selected_asset_ids": selected,
        "selection_mode": selection_mode,
    }
    created = request_json(
        "POST",
        f"/v1/schools/{SCHOOL_SLUG}/cv/runs",
        payload=payload,
        token=token,
    )
    run_id = created["run_id"]
    wait_for_run(run_id, token)
    result = request_json(
        "GET",
        f"/v1/schools/{SCHOOL_SLUG}/cv/runs/{run_id}/result",
        token=token,
    )
    if result.get("run_id") != run_id:
        raise RuntimeError(f"Result run ID does not match created run {run_id}.")
    if result.get("student_mastery_emitted") is not False:
        raise RuntimeError("CV training unexpectedly emitted student mastery evidence.")
    if result.get("test_evaluated") is not True:
        raise RuntimeError("Held-out test evaluation was not completed.")

    artifact = MODEL_ROOT / run_id / "classifier.joblib"
    if not artifact.is_file():
        raise RuntimeError(f"Model artifact was not saved to private model storage for run {run_id}.")
    digest = hashlib.sha256(artifact.read_bytes()).hexdigest()
    if digest != result.get("model_sha256"):
        raise RuntimeError(f"Model artifact checksum mismatch for run {run_id}.")

    actual_counts = result.get("training_class_counts")
    if actual_counts != counts:
        raise RuntimeError(
            f"Actual training class counts differ from the requested intervention: {actual_counts}"
        )
    if result.get("selection_mode") != selection_mode:
        raise RuntimeError("The API training result reports an unexpected selection mode.")
    expected_training_hash = hashlib.sha256(
        "\n".join(sorted(selected)).encode()
    ).hexdigest()
    if result.get("split_hashes", {}).get("training_selected") != expected_training_hash:
        raise RuntimeError("The recorded training selection fingerprint does not match the selected assets.")

    return result, {
        "run_id": run_id,
        "selection_mode": selection_mode,
        "training_class_counts": actual_counts,
        "selected_asset_ids": selected,
        "selected_asset_ids_sha256": hashlib.sha256("\n".join(sorted(selected)).encode()).hexdigest(),
        "model_id": result.get("model_id"),
        "model_sha256": digest,
        "artifact_size_bytes": artifact.stat().st_size,
        "artifact_relative_location": f"{run_id}/classifier.joblib",
        "metrics": result.get("metrics"),
        "confusion_matrix": result.get("metrics", {}).get("test", {}).get("confusion_matrix"),
        "split_hashes": result.get("split_hashes"),
        "evaluation_config": result.get("evaluation_config"),
    }


def main() -> None:
    api = urlsplit(BASE_URL)
    database_url = make_url(os.environ["LUBNA_DATABASE_URL"]).set(drivername="postgresql+psycopg")
    if (
        api.scheme not in {"http", "https"}
        or api.hostname not in LOOPBACK_HOSTS
        or api.username or api.password or api.path or api.query or api.fragment
        or database_url.host not in LOOPBACK_HOSTS
        or not (database_url.database or "").startswith(TEAM_TESTING_DATABASE_PREFIX)
        or database_url.query
    ):
        raise RuntimeError("Use separate synthetic team-testing resources on loopback.")
    if not DATASET_ROOT.is_dir():
        raise RuntimeError(f"T05 workspace does not exist: {DATASET_ROOT}")
    if MODEL_ROOT == DATASET_ROOT or MODEL_ROOT in DATASET_ROOT.parents or DATASET_ROOT in MODEL_ROOT.parents:
        raise RuntimeError("Dataset and model storage must be separate.")
    if MODEL_ROOT == Path(os.environ["GITHUB_WORKSPACE"]).resolve() or Path(os.environ["GITHUB_WORKSPACE"]).resolve() in MODEL_ROOT.parents:
        raise RuntimeError("Model artifacts must be stored outside the Git checkout.")

    registry = DatasetRegistry(DATASET_ROOT)
    contract = registry.contract
    if contract.get("classroom_release_ready") is not False:
        raise RuntimeError("T05 classroom release flag must remain false.")
    if contract.get("dataset_id") != DATASET_ID or contract.get("dataset_version") != DATASET_VERSION:
        raise RuntimeError("T05 dataset identity does not match the pinned T07 contract.")
    if any(
        row.get("usage_rights_status") != "SOURCE_LICENSE_DECLARED"
        or str(row.get("source_license_allows_classroom_use", "")).lower() != "true"
        for row in registry.rows
    ):
        raise RuntimeError("T05 per-asset source-license manifest is incomplete or unapproved.")

    health = request_json("GET", "/healthz")
    if health.get("status") != "ok":
        raise RuntimeError("LUBNA API health check did not return ok.")

    session = request_json(
        "POST",
        f"/v1/schools/{SCHOOL_SLUG}/auth/session",
        payload={"role": "student", "username": "student", "password": STUDENT_PASSWORD},
    )
    token = session["session_token"]
    membership_id = UUID(session["membership_id"])
    if session.get("role") != "student":
        raise RuntimeError("Synthetic API session is not a student session.")

    catalog = request_json(
        "GET",
        f"/v1/schools/{SCHOOL_SLUG}/cv/catalog/fruits",
        token=token,
    )
    if catalog.get("manifest_sha256") != registry.manifest_sha256:
        raise RuntimeError("Authenticated catalog manifest does not match the prepared T05 workspace.")
    if catalog.get("dataset_id") != DATASET_ID or catalog.get("dataset_version") != DATASET_VERSION:
        raise RuntimeError("Authenticated catalog dataset identity mismatch.")

    v1_result, v1 = run_training(
        token,
        catalog,
        {"apple": 10, "cherry": 10, "tomato": 10},
        "balanced",
    )
    v2_result, v2 = run_training(
        token,
        catalog,
        {"apple": 20, "cherry": 10, "tomato": 5},
        "class_balance_experiment",
    )
    if v1["run_id"] == v2["run_id"]:
        raise RuntimeError("V1 and V2 must have distinct API run IDs.")
    for split in ("validation", "test"):
        if v1["split_hashes"].get(split) != v2["split_hashes"].get(split):
            raise RuntimeError(f"V1 and V2 {split} evaluation fingerprints do not match.")
    if v1["split_hashes"].get("training_selected") == v2["split_hashes"].get("training_selected"):
        raise RuntimeError("V1 and V2 must use different selected training assets.")
    if v1["evaluation_config"] != v2["evaluation_config"]:
        raise RuntimeError("V1 and V2 evaluation configurations do not match.")

    comparison = request_json(
        "POST",
        f"/v1/schools/{SCHOOL_SLUG}/cv/comparisons",
        token=token,
        payload={
            "v1_run_id": v1["run_id"],
            "v2_run_id": v2["run_id"],
            "change_type": "class_balance",
            "rationale": (
                "V2 changed only training class counts from 10/10/10 to 20/10/5; "
                "the T05 manifest, model configuration, and held-out splits stayed fixed."
            ),
        },
    )
    comparison_id = comparison["comparison_id"]
    if comparison.get("comparable") is not True:
        raise RuntimeError(f"T08 rejected the API-created runs: {comparison.get('comparison_reasons')}")
    if comparison.get("training_data_change", {}).get("changed") is not True:
        raise RuntimeError("T08 did not record the intended training-data intervention.")
    if comparison.get("student_mastery_emitted") is not False:
        raise RuntimeError("T08 comparison unexpectedly emitted student mastery evidence.")

    engine = create_engine(database_url, hide_parameters=True)
    session_factory = create_session_factory(engine)
    try:
        verify_team_testing_runtime(engine)
        with session_factory() as db, db.begin():
            db.info.update(school_slug=SCHOOL_SLUG, team_testing=True)
            bind_cv_membership(db, membership_id)
            persisted = db.get(CVRunComparison, UUID(comparison_id))
            if persisted is None:
                raise RuntimeError("T08 API returned a Comparison ID but no PostgreSQL row exists.")
            if str(persisted.v1_run_id) != v1["run_id"] or str(persisted.v2_run_id) != v2["run_id"]:
                raise RuntimeError("Persisted T08 comparison points to unexpected run IDs.")
            if persisted.change_type != "class_balance":
                raise RuntimeError("Persisted T08 comparison has the wrong change type.")
            persisted_runs = [db.get(CVTrainingRun, UUID(run_id)) for run_id in (v1["run_id"], v2["run_id"])]
            if any(row is None or row.status != "completed" for row in persisted_runs):
                raise RuntimeError("One or both API training run rows are not persisted as completed.")
            if len({row.membership_id for row in persisted_runs}) != 1:
                raise RuntimeError("V1 and V2 are not owned by the same authenticated student membership.")
            api_comparison_payload = {
                key: value
                for key, value in comparison.items()
                if key not in {"comparison_id", "change_type", "rationale"}
            }
            if persisted.comparison != api_comparison_payload:
                raise RuntimeError("The persisted comparison payload differs from the API response.")
        for slug, member in (
            ("unrelated-school-scope", membership_id),
            (SCHOOL_SLUG, uuid4()),
        ):
            with session_factory() as db, db.begin():
                db.info.update(school_slug=slug, team_testing=True)
                bind_cv_membership(db, member)
                if db.get(CVRunComparison, UUID(comparison_id)) is not None:
                    raise RuntimeError("Out-of-scope RLS check exposed a comparison row.")
                if db.get(CVTrainingRun, UUID(v1["run_id"])) is not None:
                    raise RuntimeError("Out-of-scope RLS check exposed a training run.")
    finally:
        engine.dispose()

    source_commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    evidence = {
        "acceptance_status": "PASS",
        "execution_mode": "real_authenticated_api_and_postgresql",
        "source_commit_sha": source_commit,
        "dataset": {
            "dataset_id": DATASET_ID,
            "dataset_version": DATASET_VERSION,
            "manifest_sha256": registry.manifest_sha256,
            "total_images": contract.get("total_images"),
            "class_count": contract.get("total_classes"),
            "split_counts": contract.get("split_counts"),
            "split_identifiers": contract.get("split_identifiers"),
            "classroom_release_ready": contract.get("classroom_release_ready"),
            "approved_for_classroom_use": True,
            "usage_rights_status": "SOURCE_LICENSE_DECLARED",
            "licensing_manifest": contract.get("manifests", {}).get("licensing"),
            "source_revisions": contract.get("sources"),
        },
        "student_session": {"authenticated": True, "role": "student", "synthetic": True},
        "v1": v1,
        "v2": v2,
        "comparison": {
            "comparison_id": comparison_id,
            "persisted_in_postgresql": True,
            "change_type": comparison.get("change_type"),
            "comparable": comparison.get("comparable"),
            "comparison_reasons": comparison.get("comparison_reasons"),
            "metrics": comparison.get("metrics"),
            "training_data_change": comparison.get("training_data_change"),
            "student_mastery_emitted": comparison.get("student_mastery_emitted"),
        },
        "verification": {
            "authenticated_api": True,
            "distinct_api_run_ids": True,
            "both_runs_completed": True,
            "model_artifact_checksums_verified": True,
            "validation_test_fingerprints_match": True,
            "postgresql_run_rows_verified": True,
            "postgresql_comparison_row_verified": True,
            "database_role_bypasses_rls": False,
            "cross_school_rls_isolation_verified": True,
            "classroom_release_flags_unchanged": True,
            "student_mastery_not_emitted": True,
            "camera_required": False,
        },
    }
    EVIDENCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVIDENCE_PATH.write_text(json.dumps(evidence, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"REAL T05 -> T07 -> T08 API ACCEPTANCE: PASS")
    print(f"V1 run ID: {v1['run_id']}")
    print(f"V2 run ID: {v2['run_id']}")
    print(f"Comparison ID: {comparison_id}")
    print(f"V1 test accuracy / macro F1: {v1['metrics']['test']['accuracy']} / {v1['metrics']['test']['macro_f1']}")
    print(f"V2 test accuracy / macro F1: {v2['metrics']['test']['accuracy']} / {v2['metrics']['test']['macro_f1']}")
    print(f"Evidence: {EVIDENCE_PATH}")


if __name__ == "__main__":
    main()
