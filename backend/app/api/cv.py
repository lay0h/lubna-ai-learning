"""T07 student-scoped computer-vision training API."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.database.cv_training import CVTrainingRun
from app.schemas.cv import CreateCVRun, CVRunView
from app.services.access_errors import AccessError
from app.services.cv_dataset import DatasetContractError, DatasetRegistry
from app.services.cv_runs import CVQueueFull

router = APIRouter(
    prefix="/v1/schools/{school_slug}/cv",
    tags=["T07 computer vision"],
)


def _view(row: CVTrainingRun) -> CVRunView:
    return CVRunView(
        run_id=row.id,
        status=row.status,
        stage=row.stage,
        progress=row.progress,
        dataset_id=row.dataset_id,
        dataset_version=row.dataset_version,
        category_id=row.category_id,
        selected_count=len(row.selected_asset_ids),
        split_hashes=row.split_hashes,
        model_id=row.model_id,
        metrics=row.result.get("metrics") if row.result else None,
        error=row.error,
        created_at=row.created_at,
        started_at=row.started_at,
        completed_at=row.completed_at,
    )


def _owned_run(db, student, run_id: UUID) -> CVTrainingRun:
    member = student.membership
    row = db.scalar(
        select(CVTrainingRun).where(
            CVTrainingRun.id == run_id,
            CVTrainingRun.school_id == member.school_id,
            CVTrainingRun.classroom_id == member.classroom_id,
            CVTrainingRun.membership_id == member.id,
        )
    )
    if row is None:
        raise AccessError(404, "CV_RUN_NOT_FOUND", "This training run is unavailable.")
    return row


def _mark_worker_lost(row: CVTrainingRun) -> None:
    row.status = "failed"
    row.stage = "failed"
    row.error = {"code": "WORKER_RESTARTED"}
    row.completed_at = datetime.now(UTC)
    row.updated_at = row.completed_at


@router.post("/runs", response_model=CVRunView, status_code=202)
def create_run(
    data: CreateCVRun,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    settings = request.app.state.settings
    manager = getattr(request.app.state, "cv_training_manager", None)
    if manager is None:
        raise AccessError(503, "CV_SERVICE_UNAVAILABLE", "The training service is unavailable.")
    if settings.cv_dataset_root is None or settings.cv_model_dir is None:
        raise AccessError(503, "CV_STORAGE_NOT_CONFIGURED", "T07 private storage is not configured.")

    with db.begin():
        student = principal(db, school_slug, token)
        member = student.membership
        existing = db.scalar(
            select(CVTrainingRun.id)
            .where(
                CVTrainingRun.school_id == member.school_id,
                CVTrainingRun.classroom_id == member.classroom_id,
                CVTrainingRun.membership_id == member.id,
                CVTrainingRun.status.in_(("queued", "running")),
            )
            .limit(1)
        )
        if existing is not None:
            raise AccessError(
                409, "CV_RUN_IN_PROGRESS", "Finish or cancel the current training run first."
            )
        try:
            registry = DatasetRegistry(settings.cv_dataset_root)
            selection = registry.validate_selection(
                dataset_id=data.dataset_id,
                dataset_version=data.dataset_version,
                manifest_sha256=data.manifest_sha256,
                category_id=data.category_id,
                selected_asset_ids=data.selected_asset_ids,
            )
        except DatasetContractError:
            raise AccessError(
                409, "CV_DATASET_INVALID", "The selected images do not match the T05 dataset."
            ) from None

        row = CVTrainingRun(
            id=uuid4(),
            school_id=member.school_id,
            classroom_id=member.classroom_id,
            membership_id=member.id,
            dataset_id=selection.dataset_id,
            dataset_version=selection.dataset_version,
            manifest_sha256=selection.manifest_sha256,
            category_id=selection.category_id,
            selected_asset_ids=list(selection.selected_asset_ids),
            split_hashes=selection.split_hashes,
            status="queued",
            stage="queued",
            progress=0,
        )
        db.add(row)
        db.flush()
        run_id = row.id

    try:
        manager.submit(run_id, school_slug)
    except CVQueueFull:
        with db.begin():
            row = db.get(CVTrainingRun, run_id)
            if row is not None and row.status == "queued":
                row.status = "failed"
                row.stage = "failed"
                row.error = {"code": "WORKER_QUEUE_FULL"}
                row.completed_at = datetime.now(UTC)
        raise AccessError(429, "CV_QUEUE_FULL", "Training is busy. Try again shortly.") from None
    except RuntimeError:
        with db.begin():
            row = db.get(CVTrainingRun, run_id)
            if row is not None and row.status == "queued":
                row.status = "failed"
                row.stage = "failed"
                row.error = {"code": "WORKER_UNAVAILABLE"}
                row.completed_at = datetime.now(UTC)
        raise AccessError(503, "CV_SERVICE_UNAVAILABLE", "The training service is unavailable.") from None

    return _view(row)


@router.get("/runs/{run_id}", response_model=CVRunView)
def get_run(
    run_id: UUID,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        student = principal(db, school_slug, token)
        row = _owned_run(db, student, run_id)
        manager = getattr(request.app.state, "cv_training_manager", None)
        if row.status in {"queued", "running"} and (
            manager is None or not manager.is_active(run_id)
        ):
            _mark_worker_lost(row)
        return _view(row)


@router.post("/runs/{run_id}/cancel", response_model=CVRunView)
def cancel_run(
    run_id: UUID,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    manager = getattr(request.app.state, "cv_training_manager", None)
    with db.begin():
        student = principal(db, school_slug, token)
        row = _owned_run(db, student, run_id)
        if row.status not in {"queued", "running"}:
            raise AccessError(409, "CV_RUN_NOT_CANCELLABLE", "This training run has finished.")
        if manager is None or not manager.cancel(run_id):
            _mark_worker_lost(row)
            return _view(row)
        row.cancel_requested_at = datetime.now(UTC)
    return _view(row)


@router.get("/runs/{run_id}/result")
def get_result(
    run_id: UUID,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        student = principal(db, school_slug, token)
        row = _owned_run(db, student, run_id)
        if row.status != "completed" or row.result is None:
            raise AccessError(409, "CV_RESULT_NOT_READY", "Training results are not ready.")
        result = {
            key: value
            for key, value in row.result.items()
            if key != "artifact_path"
        }
        return {
            "run_id": str(row.id),
            "model_id": row.model_id,
            "dataset_id": row.dataset_id,
            "dataset_version": row.dataset_version,
            "manifest_sha256": row.manifest_sha256,
            "category_id": row.category_id,
            "selected_asset_ids": row.selected_asset_ids,
            "split_hashes": row.split_hashes,
            **result,
        }
