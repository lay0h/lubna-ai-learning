"""Single-process background worker for classroom-scoped T07 training runs."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from threading import Event, Lock
from uuid import UUID

from app.config import TEAM_TESTING_SCHOOL_SLUG, Settings
from app.database.cv_training import CVTrainingRun, bind_cv_membership
from app.database.models import PREVIEW_SCHOOL_SLUG
from app.services.cv_cloud_storage import CloudCVStorage, CloudCVStorageError
from app.services.cv_dataset import DatasetContractError, DatasetRegistry
from app.services.cv_model import (
    CVRuntimeUnavailable,
    CVTrainingCancelled,
    CVTrainingTimeout,
    train_cv_model,
)


class CVTrainingQueueFull(RuntimeError):
    """The configured number of active and queued runs has been reached."""


class CVTrainingManager:
    def __init__(
        self,
        session_factory,
        settings: Settings,
        *,
        cloud_storage: CloudCVStorage | None = None,
        dataset_registry: DatasetRegistry | None = None,
    ):
        self._session_factory = session_factory
        self._settings = settings
        self._cloud_storage = cloud_storage
        self._dataset_registry = dataset_registry
        school_slug = (
            TEAM_TESTING_SCHOOL_SLUG if settings.team_testing else PREVIEW_SCHOOL_SLUG
        )
        if settings.hosted_team_testing:
            school_slug = settings.hosted_demo_school_slug
        self._scope = {
            "school_slug": school_slug,
            "preview_mode": settings.full_journey_preview,
            "team_testing": settings.team_testing,
            "hosted_team_testing": settings.hosted_team_testing,
        }
        self._executor = ThreadPoolExecutor(
            max_workers=1, thread_name_prefix="lubna-t07-cv"
        )
        self._events: dict[UUID, Event] = {}
        self._lock = Lock()
        self._closed = False

    def submit(self, run_id: UUID, membership_id: UUID) -> None:
        with self._lock:
            if self._closed:
                raise RuntimeError("T07 training worker is shutting down.")
            if run_id in self._events:
                raise RuntimeError("T07 run is already scheduled.")
            if len(self._events) >= self._settings.cv_max_active_runs:
                raise CVTrainingQueueFull("T07 training queue is full.")
            event = Event()
            self._events[run_id] = event
        try:
            self._executor.submit(self._execute, run_id, membership_id, event)
        except Exception:
            with self._lock:
                self._events.pop(run_id, None)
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
        self._executor.shutdown(wait=True, cancel_futures=True)

    def _progress(
        self, run_id: UUID, membership_id: UUID, stage: str, progress: int
    ) -> None:
        with self._session_factory() as db:
            db.info.update(self._scope)
            with db.begin():
                bind_cv_membership(db, membership_id)
                row = db.get(CVTrainingRun, run_id)
                if row is None or row.status != "running":
                    return
                row.stage = stage
                row.progress = progress
                row.updated_at = datetime.now(UTC)

    def _finish(
        self,
        run_id: UUID,
        membership_id: UUID,
        *,
        status: str,
        error: dict | None = None,
        result: dict | None = None,
    ) -> None:
        with self._session_factory() as db:
            db.info.update(self._scope)
            with db.begin():
                bind_cv_membership(db, membership_id)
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

    def _execute(self, run_id: UUID, membership_id: UUID, cancel_event: Event) -> None:
        try:
            with self._session_factory() as db:
                db.info.update(self._scope)
                with db.begin():
                    bind_cv_membership(db, membership_id)
                    row = db.get(CVTrainingRun, run_id)
                    if row is None or row.status != "queued":
                        return
                    if row.cancel_requested_at is not None or cancel_event.is_set():
                        row.status = "cancelled"
                        row.stage = "cancelled"
                        row.error = {"code": "TRAINING_CANCELLED"}
                        row.completed_at = datetime.now(UTC)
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
                        "selection_mode": row.selection_mode,
                    }

            if (
                self._settings.cv_dataset_root is None
                or self._settings.cv_model_dir is None
            ):
                raise DatasetContractError(
                    "T07 private dataset/model storage is not configured."
                )
            registry = self._dataset_registry or DatasetRegistry(
                self._settings.cv_dataset_root
            )
            selection = registry.validate_selection(**selection_request)

            def report(stage: str, progress: int) -> None:
                if stage == "completed" and self._cloud_storage is not None:
                    stage, progress = "publishing_artifact", 99
                self._progress(run_id, membership_id, stage, progress)

            result = train_cv_model(
                registry=registry,
                selection=selection,
                run_id=run_id,
                model_dir=self._settings.cv_model_dir,
                cancel_event=cancel_event,
                budget_seconds=self._settings.cv_runtime_budget_seconds,
                report=report,
            )
            if self._cloud_storage is not None:
                if cancel_event.is_set():
                    raise CVTrainingCancelled()
                result["artifact_path"] = self._cloud_storage.publish_model(
                    self._settings.cv_model_dir, run_id, result["model_sha256"]
                )
                if cancel_event.is_set():
                    raise CVTrainingCancelled()
            self._finish(run_id, membership_id, status="completed", result=result)
        except CVTrainingCancelled:
            self._finish(
                run_id,
                membership_id,
                status="cancelled",
                error={"code": "TRAINING_CANCELLED"},
            )
        except CVTrainingTimeout:
            self._finish(
                run_id,
                membership_id,
                status="failed",
                error={"code": "RUNTIME_BUDGET_EXCEEDED"},
            )
        except CloudCVStorageError:
            self._finish(
                run_id,
                membership_id,
                status="failed",
                error={"code": "CV_STORAGE_UNAVAILABLE"},
            )
        except DatasetContractError:
            self._finish(
                run_id,
                membership_id,
                status="failed",
                error={"code": "DATASET_INVALID"},
            )
        except CVRuntimeUnavailable:
            self._finish(
                run_id,
                membership_id,
                status="failed",
                error={"code": "MODEL_RUNTIME_UNAVAILABLE"},
            )
        except Exception:  # noqa: BLE001
            self._finish(
                run_id,
                membership_id,
                status="failed",
                error={"code": "TRAINING_FAILED"},
            )
        finally:
            with self._lock:
                self._events.pop(run_id, None)
