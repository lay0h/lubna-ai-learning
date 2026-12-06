"""Single-process background worker for classroom-scoped T07 training runs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import BoundedSemaphore, Event, Lock
from uuid import UUID

from sqlalchemy import select

from app.config import Settings
from app.database.cv_training import CVTrainingRun
from app.services.cv_dataset import DatasetContractError, DatasetRegistry
from app.services.cv_model import (
    CVRuntimeUnavailable,
    CVTrainingCancelled,
    CVTrainingTimeout,
    train_cv_model,
)


class CVQueueFull(Exception):
    pass


class CVTrainingManager:
    def __init__(self, session_factory, settings: Settings):
        self._session_factory = session_factory
        self._settings = settings
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="lubna-t07-cv"
        )
        self._events: dict[UUID, Event] = {}
        self._slots = BoundedSemaphore(3)  # one running job and at most two queued
        self._lock = Lock()
        self._closed = False

    def submit(self, run_id: UUID, school_slug: str) -> None:
        if not self._slots.acquire(blocking=False):
            raise CVQueueFull()
        with self._lock:
            if self._closed:
                self._slots.release()
                raise RuntimeError("T07 training worker is shutting down.")
            if run_id in self._events:
                self._slots.release()
                raise RuntimeError("T07 run is already scheduled.")
            event = Event()
            self._events[run_id] = event
        try:
            self._executor.submit(self._execute, run_id, school_slug, event)
        except Exception:
            with self._lock:
                self._events.pop(run_id, None)
            self._slots.release()
            raise

    def is_active(self, run_id: UUID) -> bool:
        with self._lock:
            return run_id in self._events

    def cancel(self, run_id: UUID) -> bool:
        with self._lock:
            event = self._events.get(run_id)
            if event is None:
                return False
            event.set()
            return True

    def shutdown(self) -> None:
        with self._lock:
            self._closed = True
            for event in self._events.values():
                event.set()
        # Let queued tasks start, observe cancellation, and persist a terminal state.
        self._executor.shutdown(wait=True, cancel_futures=False)

    def _progress(
        self, run_id: UUID, school_slug: str, stage: str, progress: int
    ) -> None:
        with self._session_factory() as db:
            db.info["school_slug"] = school_slug
            with db.begin():
                row = db.get(CVTrainingRun, run_id)
                if row is None or row.status != "running":
                    return
                row.stage = stage
                row.progress = progress
                row.updated_at = datetime.now(UTC)

    def _finish(
        self,
        run_id: UUID,
        school_slug: str,
        *,
        status: str,
        error: dict | None = None,
        result: dict | None = None,
    ) -> None:
        with self._session_factory() as db:
            db.info["school_slug"] = school_slug
            with db.begin():
                row = db.get(CVTrainingRun, run_id)
                if row is None:
                    return
                if row.status in {"completed", "cancelled", "failed"}:
                    return
                row.status = status
                row.stage = status
                row.error = error
                row.completed_at = datetime.now(UTC)
                row.updated_at = row.completed_at
                if result is not None:
                    row.result = result
                    row.model_id = result["model_id"]
                    row.model_sha256 = result["model_sha256"]
                    row.artifact_path = result["artifact_path"]
                    row.progress = 100

    def _execute(self, run_id: UUID, school_slug: str, cancel_event: Event) -> None:
        try:
            with self._session_factory() as db:
                db.info["school_slug"] = school_slug
                with db.begin():
                    row = db.get(CVTrainingRun, run_id)
                    if row is None or row.status != "queued":
                        return
                    if row.cancel_requested_at is not None or cancel_event.is_set():
                        row.status = "cancelled"
                        row.stage = "cancelled"
                        row.error = {"code": "TRAINING_CANCELLED"}
                        row.completed_at = datetime.now(UTC)
                        row.updated_at = row.completed_at
                        return
                    row.status = "running"
                    row.stage = "validating_dataset"
                    row.progress = 1
                    row.started_at = datetime.now(UTC)
                    selection_request = {
                        "dataset_id": row.dataset_id,
                        "dataset_version": row.dataset_version,
                        "manifest_sha256": row.manifest_sha256,
                        "category_id": row.category_id,
                        "selected_asset_ids": list(row.selected_asset_ids),
                    }

            if self._settings.cv_dataset_root is None or self._settings.cv_model_dir is None:
                raise DatasetContractError("T07 private dataset/model storage is not configured.")
            registry = DatasetRegistry(self._settings.cv_dataset_root)
            selection = registry.validate_selection(**selection_request)
            result = train_cv_model(
                registry=registry,
                selection=selection,
                run_id=run_id,
                model_dir=self._settings.cv_model_dir,
                cancel_event=cancel_event,
                budget_seconds=self._settings.cv_runtime_budget_seconds,
                report=lambda stage, progress: self._progress(
                    run_id, school_slug, stage, progress
                ),
            )
            self._finish(run_id, school_slug, status="completed", result=result)
        except CVTrainingCancelled:
            self._finish(
                run_id,
                school_slug,
                status="cancelled",
                error={"code": "TRAINING_CANCELLED"},
            )
        except CVTrainingTimeout:
            self._finish(
                run_id,
                school_slug,
                status="failed",
                error={"code": "RUNTIME_BUDGET_EXCEEDED"},
            )
        except DatasetContractError:
            self._finish(
                run_id,
                school_slug,
                status="failed",
                error={"code": "DATASET_INVALID"},
            )
        except CVRuntimeUnavailable:
            self._finish(
                run_id,
                school_slug,
                status="failed",
                error={"code": "MODEL_RUNTIME_UNAVAILABLE"},
            )
        except Exception as exc:
            self._finish(
                run_id,
                school_slug,
                status="failed",
                error={"code": "TRAINING_FAILED", "type": type(exc).__name__},
            )
        finally:
            with self._lock:
                self._events.pop(run_id, None)
            self._slots.release()
