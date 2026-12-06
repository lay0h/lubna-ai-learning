import asyncio
import hashlib
from uuid import UUID, uuid4

from sqlalchemy.orm import Session
from app.database.micro_challenges import MicroAssignment
from pathlib import Path
from threading import Event

from app.services import cv_dataset
from app.services.cv_model import CVTrainingCancelled
from test_access_api import authorization, client_for, database, path, sign_in
from test_cv_dataset import _write_workspace


def _prepare(root: Path, monkeypatch):
    _rows, selected = _write_workspace(root)
    manifest = root / "manifests" / "dataset_manifest.csv"
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    monkeypatch.setattr(cv_dataset, "MANIFEST_SHA256", digest)
    return selected, digest


def _fake_result(run_id, test_split_sha256='b' * 64):
    return {
        "model_id": f"t07-animals-{run_id}",
        "model_sha256": "a" * 64,
        "artifact_path": "/private/models/classifier.joblib",
        "duration_seconds": 0.25,
        "model_config": {"backbone": "MobileNetV2"},
        "preprocessing": {"image_size": [224, 224]},
        "metrics": {
            "training": {"accuracy": 1.0, "macro_f1": 1.0},
            "validation": {"accuracy": 0.9, "macro_f1": 0.9},
            "test": {"accuracy": 0.88, "macro_f1": 0.87},
        },
        "test_split_sha256": test_split_sha256,
        "predictions": [],
        "test_evaluated": True,
        "student_mastery_emitted": False,
        "camera_required": False,
    }


def test_cv_run_is_authenticated_scoped_and_returns_private_result(
    database, tmp_path, monkeypatch
):
    settings, engine, alpha, beta, _ = database
    dataset_root = tmp_path / "dataset"
    selected, manifest_sha = _prepare(dataset_root, monkeypatch)
    model_root = tmp_path / "private-models"
    settings = settings.model_copy(
        update={
            "cv_dataset_root": dataset_root,
            "cv_model_dir": model_root,
            "cv_student_enabled": True,
        }
    )

    def fake_train(*, run_id, selection, report, **_kwargs):
        report("evaluating_held_out_test", 90)
        return _fake_result(run_id, selection.split_hashes["test"])

    monkeypatch.setattr("app.services.cv_runs.train_cv_model", fake_train)

    async def scenario():
        async with client_for(settings) as client:
            alpha_session = await sign_in(client, alpha, "student")
            alpha_auth = authorization(alpha_session["session_token"])
            beta_session = await sign_in(client, beta, "student")
            beta_auth = authorization(beta_session["session_token"])
            payload = {
                "dataset_id": cv_dataset.DATASET_ID,
                "dataset_version": cv_dataset.DATASET_VERSION,
                "manifest_sha256": manifest_sha,
                "category_id": "animals",
                "selected_asset_ids": selected,
            }
            created = await client.post(
                path(alpha, "cv/runs"), headers=alpha_auth, json=payload
            )
            assert created.status_code == 202, created.text
            run_id = created.json()["run_id"]

            assert created.json()["selected_count"] == 20
            assert created.json()["dataset_version"] == cv_dataset.DATASET_VERSION

            foreign = await client.get(
                path(beta, f"cv/runs/{run_id}"), headers=beta_auth
            )
            assert foreign.status_code == 404
            assert foreign.json()["code"] == "CV_RUN_NOT_FOUND"

            current = None
            for _ in range(200):
                reply = await client.get(
                    path(alpha, f"cv/runs/{run_id}"), headers=alpha_auth
                )
                assert reply.status_code == 200, reply.text
                current = reply.json()
                if current["status"] in {"completed", "failed", "cancelled"}:
                    break
                await asyncio.sleep(0.01)

            assert current["status"] == "completed"
            assert current["progress"] == 100
            assert current["model_id"] == f"t07-animals-{run_id}"

            result = await client.get(
                path(alpha, f"cv/runs/{run_id}/result"), headers=alpha_auth
            )
            assert result.status_code == 200, result.text
            summary = result.json()
            assert summary["summary_schema_version"] == "1.0.0"
            assert summary["run_id"] == run_id
            assert summary["model_id"] == f"t07-animals-{run_id}"
            assert summary["model_sha256"] == "a" * 64
            assert summary["dataset_id"] == cv_dataset.DATASET_ID
            assert summary["dataset_version"] == cv_dataset.DATASET_VERSION
            assert summary["manifest_sha256"] == manifest_sha
            assert set(summary["selected_asset_ids"]) == set(selected)
            assert summary["split_hashes"]["test"] == summary["test_split_sha256"]
            assert summary["evaluation_config"]["protocol"] == "t05-fixed-splits-v1"
            assert summary["evaluation_config"]["validation_split_sha256"] == summary["split_hashes"]["validation"]
            assert summary["evaluation_config"]["test_split_sha256"] == summary["split_hashes"]["test"]
            assert summary["evaluation_config"]["test_is_held_out"] is True
            assert summary["evaluation_config"]["metric_names"] == ["accuracy", "macro_f1"]
            assert summary["model_config"]["backbone"] == "MobileNetV2"
            assert summary["preprocessing"]["image_size"] == [224, 224]
            assert summary["metrics"]["test"]["accuracy"] == 0.88
            assert summary["test_evaluated"] is True
            assert summary["student_mastery_emitted"] is False
            assert "artifact_path" not in summary

            # A completed model run must not count as student mastery.
            # Reuse the actual T15 assessment API and T13 evidence projection.
            for skill in ("t13-label-quality", "t13-prediction-errors"):
                adaptive = path(alpha, f"learning/adaptive/skills/{skill}")
                before = await client.get(adaptive, headers=alpha_auth)
                assert before.status_code == 200, before.text
                assert before.json()["independent_observations"] == 0
                mission = await client.post(
                    path(alpha, f"learning/micro/skills/{skill}/next"),
                    headers=alpha_auth, json={},
                )
                assert mission.status_code == 200, mission.text
                assignment = mission.json()
                assert assignment["challenge"]["mode"] == "independent"
                with Session(engine) as session:
                    answers = session.get(MicroAssignment, UUID(assignment["id"])).scoring["answer"]
                attempt_path = path(alpha, f"learning/micro/assignments/{assignment['id']}/attempts")
                body = {"event": str(uuid4()), "answers": answers}
                attempt = await client.post(attempt_path, headers=alpha_auth, json=body)
                assert attempt.status_code == 200, attempt.text
                assert attempt.json()["independent_observations"] == 1
                replay = await client.post(attempt_path, headers=alpha_auth, json=body)
                assert replay.json() == attempt.json()
                after = await client.get(adaptive, headers=alpha_auth)
                assert after.json()["independent_observations"] == 1


    asyncio.run(scenario())


def test_cv_catalog_is_authenticated_and_contains_training_assets_only(
    database, tmp_path, monkeypatch
):
    settings, _engine, alpha, _beta, _ = database
    dataset_root = tmp_path / "dataset"
    _selected, _manifest_sha = _prepare(dataset_root, monkeypatch)
    settings = settings.model_copy(update={"cv_dataset_root": dataset_root, "cv_student_enabled": True})

    async def scenario():
        async with client_for(settings) as client:
            anonymous = await client.get(path(alpha, "cv/catalog/animals"))
            assert anonymous.status_code == 401

            session = await sign_in(client, alpha, "student")
            auth = authorization(session["session_token"])
            response = await client.get(
                path(alpha, "cv/catalog/animals"), headers=auth
            )
            assert response.status_code == 200, response.text
            catalog = response.json()
            assert catalog["dataset_version"] == cv_dataset.DATASET_VERSION
            assert catalog["images_per_class"] == 10
            assert {entry["class_name"] for entry in catalog["classes"]} == {"cat", "dog"}

            registry = cv_dataset.DatasetRegistry(dataset_root)
            evaluation_ids = {
                row["asset_id"] for row in registry.rows
                if row["split"] in {"validation", "test"}
            }
            selected_ids = [
                asset["asset_id"]
                for entry in catalog["classes"]
                for asset in entry["assets"]
            ]
            assert selected_ids
            assert len(selected_ids) == len(set(selected_ids))
            assert set(selected_ids).isdisjoint(evaluation_ids)
            assert all(
                len(entry["assets"]) == entry["available_count"] == 10
                for entry in catalog["classes"]
            )
            assert all(
                set(asset) == {"asset_id", "sample_number"}
                for entry in catalog["classes"]
                for asset in entry["assets"]
            )

    asyncio.run(scenario())


def test_cv_run_rejects_validation_asset_before_queueing(
    database, tmp_path, monkeypatch
):
    settings, _engine, alpha, _beta, _ = database
    dataset_root = tmp_path / "dataset"
    selected, manifest_sha = _prepare(dataset_root, monkeypatch)
    settings = settings.model_copy(
        update={
            "cv_dataset_root": dataset_root,
            "cv_model_dir": tmp_path / "private-models",
            "cv_student_enabled": True,
        }
    )
    rows = list(cv_dataset.DatasetRegistry(dataset_root).rows)
    validation_id = next(
        row["asset_id"] for row in rows if row["split"] == "validation"
    )
    selected[-1] = validation_id

    async def scenario():
        async with client_for(settings) as client:
            session = await sign_in(client, alpha, "student")
            reply = await client.post(
                path(alpha, "cv/runs"),
                headers=authorization(session["session_token"]),
                json={
                    "dataset_id": cv_dataset.DATASET_ID,
                    "dataset_version": cv_dataset.DATASET_VERSION,
                    "manifest_sha256": manifest_sha,
                    "category_id": "animals",
                    "selected_asset_ids": selected,
                },
            )
            assert reply.status_code == 409
            assert reply.json()["code"] == "CV_DATASET_INVALID"

    asyncio.run(scenario())


def test_cv_run_can_be_cancelled_cooperatively(
    database, tmp_path, monkeypatch
):
    settings, _engine, alpha, _beta, _ = database
    dataset_root = tmp_path / "dataset"
    selected, manifest_sha = _prepare(dataset_root, monkeypatch)
    settings = settings.model_copy(
        update={
            "cv_dataset_root": dataset_root,
            "cv_model_dir": tmp_path / "private-models",
            "cv_student_enabled": True,
        }
    )
    started = Event()

    def cancellable_train(*, cancel_event, report, **_kwargs):
        started.set()
        report("extracting_training_features", 20)
        if cancel_event.wait(5):
            raise CVTrainingCancelled()
        raise AssertionError("Test cancellation was not requested.")

    monkeypatch.setattr(
        "app.services.cv_runs.train_cv_model", cancellable_train
    )

    async def scenario():
        async with client_for(settings) as client:
            session = await sign_in(client, alpha, "student")
            auth = authorization(session["session_token"])
            created = await client.post(
                path(alpha, "cv/runs"),
                headers=auth,
                json={
                    "dataset_id": cv_dataset.DATASET_ID,
                    "dataset_version": cv_dataset.DATASET_VERSION,
                    "manifest_sha256": manifest_sha,
                    "category_id": "animals",
                    "selected_asset_ids": selected,
                },
            )
            assert created.status_code == 202, created.text
            run_id = created.json()["run_id"]
            assert await asyncio.to_thread(started.wait, 3)

            cancelled = await client.post(
                path(alpha, f"cv/runs/{run_id}/cancel"), headers=auth
            )
            assert cancelled.status_code == 200, cancelled.text

            current = None
            for _ in range(200):
                reply = await client.get(
                    path(alpha, f"cv/runs/{run_id}"), headers=auth
                )
                current = reply.json()
                if current["status"] in {"cancelled", "failed", "completed"}:
                    break
                await asyncio.sleep(0.01)

            assert current["status"] == "cancelled"
            assert current["error"]["code"] == "TRAINING_CANCELLED"

    asyncio.run(scenario())


def test_cv_status_is_authenticated_and_disabled_by_default(database):
    _settings, _engine, alpha, _beta, _ = database

    async def scenario():
        async with client_for(_settings) as client:
            anonymous = await client.get(path(alpha, "cv/status"))
            assert anonymous.status_code == 401

            session = await sign_in(client, alpha, "student")
            auth = authorization(session["session_token"])
            response = await client.get(path(alpha, "cv/status"), headers=auth)
            assert response.status_code == 200
            assert response.json() == {"available": False}

            hidden_catalog = await client.get(
                path(alpha, "cv/catalog/animals"), headers=auth
            )
            assert hidden_catalog.status_code == 404
            assert hidden_catalog.json()["code"] == "CV_ACTIVITY_UNAVAILABLE"

            hidden_run = await client.post(
                path(alpha, "cv/runs"),
                headers=auth,
                json={
                    "dataset_id": cv_dataset.DATASET_ID,
                    "dataset_version": cv_dataset.DATASET_VERSION,
                    "manifest_sha256": "a" * 64,
                    "category_id": "animals",
                    "selected_asset_ids": [f"{index:024x}" for index in range(20)],
                },
            )
            assert hidden_run.status_code == 404
            assert hidden_run.json()["code"] == "CV_ACTIVITY_UNAVAILABLE"

    asyncio.run(scenario())


def test_cv_internal_preview_checks_auth_split_and_bytes(database, tmp_path, monkeypatch):
    import base64
    import csv
    import json

    settings, _engine, alpha, beta, _ = database
    root = tmp_path / "dataset"
    rows, selected = _write_workspace(root)
    # Small synthetic JPEG-marker payload; tests byte transport, not image decoding.
    payload = bytes.fromhex("ffd8ffe000024142ffd9")
    record = next(row for row in rows if row["asset_id"] == selected[0])
    image = root / record["prepared_image_path"]
    image.write_bytes(payload)
    record["sha256"] = hashlib.sha256(payload).hexdigest()
    manifest = root / "manifests" / "dataset_manifest.csv"
    with manifest.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    contract_file = root / "manifests" / "dataset_contract.json"
    contract = json.loads(contract_file.read_text())
    contract["dataset_manifest_sha256"] = digest
    contract_file.write_text(json.dumps(contract))
    monkeypatch.setattr(cv_dataset, "MANIFEST_SHA256", digest)
    settings = settings.model_copy(update={
        "cv_dataset_root": root,
        "cv_student_enabled": True,
        "cv_internal_preview_enabled": True,
    })
    endpoint = path(alpha, f"cv/assets/{selected[0]}/preview")

    async def scenario():
        async with client_for(settings) as client:
            assert (await client.get(endpoint)).status_code == 401
            auth = authorization((await sign_in(client, alpha, "student"))["session_token"])
            foreign = authorization((await sign_in(client, beta, "student"))["session_token"])
            assert (await client.get(endpoint, headers=foreign)).status_code in {401, 403, 404}
            reply = await client.get(endpoint, headers=auth)
            assert reply.status_code == 200, reply.text
            assert reply.headers["cache-control"] == "no-store"
            assert reply.json() == {
                "asset_id": selected[0], "media_type": "image/jpeg",
                "base64": base64.b64encode(payload).decode("ascii"),
            }
            for row in rows:
                if row["split"] != "train":
                    denied = await client.get(path(alpha, f"cv/assets/{row['asset_id']}/preview"), headers=auth)
                    assert denied.status_code == 404
            image.write_bytes(b"tampered")
            assert (await client.get(endpoint, headers=auth)).status_code == 404

        async with client_for(settings.model_copy(update={"cv_internal_preview_enabled": False})) as client:
            auth = authorization((await sign_in(client, alpha, "student"))["session_token"])
            assert (await client.get(endpoint, headers=auth)).status_code == 404

    asyncio.run(scenario())
