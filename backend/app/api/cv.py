"""T07 student-scoped computer-vision training API."""

import base64
import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from fastapi import APIRouter, Request, Response
from sqlalchemy import select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.database.cv_training import CVTrainingRun
from app.schemas.cv import CreateCVRun, CVRunView
from app.services.access_errors import AccessError
from app.services.cv_dataset import DatasetContractError, DatasetRegistry
from app.services.cv_runs import CVTrainingQueueFull

router = APIRouter(
    prefix="/v1/schools/{school_slug}/cv",
    tags=["T07 computer vision"],
)


@router.get("/catalog/{category_id}")
def get_catalog(
    category_id: str,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    """Return a bounded, train-only selection catalog without filesystem paths."""
    settings = request.app.state.settings
    with db.begin():
        principal(db, school_slug, token)
        _require_student_enabled(settings)
        if settings.cv_dataset_root is None:
            raise AccessError(
                503, "CV_STORAGE_NOT_CONFIGURED", "T07 dataset storage is not configured."
            )
        try:
            registry = DatasetRegistry(settings.cv_dataset_root)
        except DatasetContractError:
            raise AccessError(
                503, "CV_DATASET_UNAVAILABLE", "The T05 dataset is unavailable."
            ) from None

        categories = registry.contract.get("categories", {})
        class_names = categories.get(category_id)
        if not isinstance(class_names, list) or len(class_names) < 2:
            raise AccessError(404, "CV_CATEGORY_NOT_FOUND", "This image category is unavailable.")

        classes = []
        for class_name in class_names:
            records = sorted(
                (
                    row for row in registry.rows
                    if row["category_id"] == category_id
                    and row["class_name"] == class_name
                    and row["split"] == "train"
                ),
                key=lambda row: row["asset_id"],
            )
            classes.append({
                "class_name": class_name,
                "available_count": len(records),
                # A deterministic, bounded choice set keeps the bridge payload small.
                "assets": [
                    {"asset_id": row["asset_id"], "sample_number": index + 1}
                    for index, row in enumerate(records[:20])
                ],
            })

        return {
            "dataset_id": registry.contract["dataset_id"],
            "dataset_version": registry.contract["dataset_version"],
            "manifest_sha256": registry.manifest_sha256,
            "category_id": category_id,
            "images_per_class": 10,
            "max_images_per_class": 20,
            "preview_available": settings.cv_internal_preview_enabled,
            "classes": classes,
        }


@router.get("/assets/{asset_id}/preview")
def get_asset_preview(
    asset_id: str,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
    response: Response,
):
    """Internal preview through the existing authenticated JSON bridge."""
    settings = request.app.state.settings
    with db.begin():
        principal(db, school_slug, token)
        _require_student_enabled(settings)
        unavailable = AccessError(404, "CV_PREVIEW_UNAVAILABLE", "Image preview unavailable.")
        if not settings.cv_internal_preview_enabled or settings.cv_dataset_root is None:
            raise unavailable
        try:
            registry = DatasetRegistry(settings.cv_dataset_root)
            row = registry.by_id.get(asset_id)
            if row is None or row["split"] != "train":
                raise unavailable
            path = registry.resolve_asset(row)
            # Read bounded bytes once and verify the exact bytes returned.
            with path.open("rb") as stream:
                payload = stream.read(2 * 1024 * 1024 + 1)
            if (
                len(payload) > 2 * 1024 * 1024
                or not payload.startswith(b"\xff\xd8\xff")
                or hashlib.sha256(payload).hexdigest() != row["sha256"]
            ):
                raise unavailable
        except (DatasetContractError, OSError):
            raise unavailable from None
        response.headers["Cache-Control"] = "no-store"
        return {"asset_id": asset_id, "media_type": "image/jpeg",
                "base64": base64.b64encode(payload).decode("ascii")}


def _require_student_enabled(settings) -> None:
    if not settings.cv_student_enabled:
        raise AccessError(404, "CV_ACTIVITY_UNAVAILABLE", "This learning activity is not available.")


@router.get("/status")
def get_status(
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        principal(db, school_slug, token)
        return {"available": request.app.state.settings.cv_student_enabled}


def _view(row: CVTrainingRun) -> CVRunView:
    return CVRunView(
        run_id=row.id,
        status=row.status,
        stage=row.stage,
        progress=row.progress,
        dataset_id=row.dataset_id,
        dataset_version=row.dataset_version,
        category_id=row.category_id,
        selection_mode=row.selection_mode,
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
    with db.begin():
        student = principal(db, school_slug, token)
        _require_student_enabled(settings)
        manager = getattr(request.app.state, "cv_training_manager", None)
        if manager is None:
            raise AccessError(503, "CV_SERVICE_UNAVAILABLE", "The training service is unavailable.")
        if settings.cv_dataset_root is None or settings.cv_model_dir is None:
            raise AccessError(503, "CV_STORAGE_NOT_CONFIGURED", "T07 private storage is not configured.")
        try:
            registry = DatasetRegistry(settings.cv_dataset_root)
            selection = registry.validate_selection(
                dataset_id=data.dataset_id,
                dataset_version=data.dataset_version,
                manifest_sha256=data.manifest_sha256,
                category_id=data.category_id,
                selected_asset_ids=data.selected_asset_ids,
                selection_mode=data.selection_mode,
            )
        except DatasetContractError:
            raise AccessError(
                409, "CV_DATASET_INVALID", "The selected images do not match the T05 dataset."
            ) from None

        row = CVTrainingRun(
            id=uuid4(),
            school_id=student.membership.school_id,
            classroom_id=student.membership.classroom_id,
            membership_id=student.membership.id,
            dataset_id=selection.dataset_id,
            dataset_version=selection.dataset_version,
            manifest_sha256=selection.manifest_sha256,
            category_id=selection.category_id,
            selection_mode=selection.selection_mode,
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
    except CVTrainingQueueFull:
        with db.begin():
            row = db.get(CVTrainingRun, run_id)
            if row is not None and row.status == "queued":
                row.status = "failed"
                row.stage = "failed"
                row.error = {"code": "TRAINING_QUEUE_FULL"}
                row.completed_at = datetime.now(UTC)
        raise AccessError(
            429, "CV_TRAINING_QUEUE_FULL", "Training is busy. Try again shortly."
        ) from None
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
        _require_student_enabled(request.app.state.settings)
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
        _require_student_enabled(request.app.state.settings)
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
    request: Request,
):
    with db.begin():
        student = principal(db, school_slug, token)
        _require_student_enabled(request.app.state.settings)
        row = _owned_run(db, student, run_id)
        if row.status != "completed" or row.result is None:
            raise AccessError(409, "CV_RESULT_NOT_READY", "Training results are not ready.")
        result = {
            key: value
            for key, value in row.result.items()
            if key != "artifact_path"
        }
        return {
            "summary_schema_version": "1.0.0",
            "run_id": str(row.id),
            "model_id": row.model_id,
            "dataset_id": row.dataset_id,
            "dataset_version": row.dataset_version,
            "manifest_sha256": row.manifest_sha256,
            "category_id": row.category_id,
            "selected_asset_ids": row.selected_asset_ids,
            "split_hashes": row.split_hashes,
            "evaluation_config": {
                "protocol": "t05-fixed-splits-v1",
                "validation_split_sha256": row.split_hashes["validation"],
                "test_split_sha256": row.split_hashes["test"],
                "metric_names": ["accuracy", "macro_f1"],
                "test_is_held_out": True,
            },
            **result,
        }
