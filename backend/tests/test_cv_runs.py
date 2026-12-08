from uuid import uuid4

import pytest

from app.config import Settings
from app.services import cv_runs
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
