from contextlib import nullcontext
from threading import Event
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.config import Settings
from app.services import cv_runs
from app.services.cv_cloud_storage import CloudCVStorageError
from app.services.cv_runs import CVTrainingManager, CVTrainingQueueFull


class DeferredExecutor:
    def __init__(self, **_kwargs):
        self.submitted = []
        self.closed = False

    def submit(self, *args):
        self.submitted.append(args)

    def shutdown(self, *, wait, cancel_futures):
        self.closed = True


def test_training_manager_bounds_active_and_queued_runs(monkeypatch):
    executor = DeferredExecutor()
    monkeypatch.setattr(cv_runs, "ThreadPoolExecutor", lambda **kwargs: executor)
    manager = CVTrainingManager(
        session_factory=lambda: None,
        settings=Settings(cv_max_active_runs=1),
    )
    first_run = uuid4()
    member = uuid4()

    manager.submit(first_run, member)

    with pytest.raises(CVTrainingQueueFull):
        manager.submit(uuid4(), member)

    assert manager.is_active(first_run)
    assert manager.cancel(first_run)
    manager.shutdown()

    assert executor.closed
    assert executor.submitted[0][3].is_set()


@pytest.mark.parametrize("storage_failure", [False, True])
def test_hosted_worker_publishes_private_model_before_completing(
    tmp_path, monkeypatch, storage_failure
):
    run_id, membership_id = uuid4(), uuid4()
    run = SimpleNamespace(
        status="queued",
        cancel_requested_at=None,
        dataset_id="synthetic",
        dataset_version="1",
        manifest_sha256="test",
        category_id="animals",
        selected_asset_ids=[],
        selection_mode="balanced",
    )
    db = SimpleNamespace(info={}, begin=nullcontext, get=lambda _model, _id: run)
    monkeypatch.setattr(cv_runs, "bind_cv_membership", lambda _db, _id: None)
    events = []
    remote_path = f"storage://private-vision/training-models/{run_id}/model.joblib"

    def train(**args):
        args["report"]("completed", 100)
        return {
            "model_id": "synthetic",
            "model_sha256": "test",
            "artifact_path": "local cache",
        }

    def publish(model_dir, sent_run_id, digest):
        assert (model_dir, sent_run_id, digest) == (tmp_path / "models", run_id, "test")
        events.append("publish")
        if storage_failure:
            raise CloudCVStorageError()
        return remote_path

    monkeypatch.setattr(cv_runs, "train_cv_model", train)
    manager = CVTrainingManager(
        session_factory=lambda: nullcontext(db),
        settings=Settings(
            hosted_team_testing=True,
            hosted_demo_school_slug="synthetic-render",
            cv_dataset_root=tmp_path / "data",
            cv_model_dir=tmp_path / "models",
        ),
        dataset_registry=SimpleNamespace(validate_selection=lambda **_kwargs: object()),
        cloud_storage=SimpleNamespace(publish_model=publish),
    )
    monkeypatch.setattr(manager, "_finish", lambda *_ids, **state: events.append(state))
    monkeypatch.setattr(manager, "_progress", lambda *_args: events.append(_args[-2:]))
    try:
        manager._execute(run_id, membership_id, Event())
    finally:
        manager.shutdown()

    assert db.info["school_slug"] == "synthetic-render"
    assert db.info["hosted_team_testing"] is True
    assert events[:-1] == [("publishing_artifact", 99), "publish"]
    state = events[-1]
    if storage_failure:
        assert state == {
            "status": "failed",
            "error": {"code": "CV_STORAGE_UNAVAILABLE"},
        }
    else:
        assert state["status"] == "completed"
        assert state["result"]["artifact_path"] == remote_path
