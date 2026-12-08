"""T07 student-scoped computer-vision training API."""

import base64
import hashlib
from datetime import UTC, datetime
from io import BytesIO
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.api.vision_lab import require_previous_station
from app.config import TEAM_TESTING_SCHOOL_SLUG
from app.database.cv_training import CVTrainingRun, bind_cv_membership
from app.database.models import PREVIEW_SCHOOL_SLUG
from app.schemas.cv import AssetId, CreateCVRun, CVRunView
from app.services.access_errors import AccessError
from app.services.cv_dataset import DatasetContractError, DatasetRegistry
from app.services.cv_runs import CVTrainingQueueFull
from app.services.world_progression import completed_stations, require_world_access

router = APIRouter(
    prefix="/v1/schools/{school_slug}/cv",
    tags=["T07 computer vision"],
)

MAX_SOURCE_IMAGE_BYTES = 4 * 1024 * 1024
MAX_PREVIEW_BYTES = 512 * 1024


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
        cv_student(db, school_slug, token, settings)
        registry = request_dataset(request)

        categories = registry.contract.get("categories", {})
        class_names = categories.get(category_id)
        if not isinstance(class_names, list) or len(class_names) < 2:
            raise AccessError(
                404, "CV_CATEGORY_NOT_FOUND", "This image category is unavailable."
            )

        classes = []
        for class_name in class_names:
            records = sorted(
                (
                    row
                    for row in registry.rows
                    if row["category_id"] == category_id
                    and row["class_name"] == class_name
                    and row["split"] == "train"
                ),
                key=lambda row: row["asset_id"],
            )
            classes.append(
                {
                    "class_name": class_name,
                    "available_count": len(records),
                    # A deterministic, bounded choice set keeps the bridge payload small.
                    "assets": [
                        {"asset_id": row["asset_id"], "sample_number": index + 1}
                        for index, row in enumerate(records[:20])
                    ],
                }
            )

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
    asset_id: AssetId,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    """Internal preview through the existing authenticated JSON bridge."""
    settings = request.app.state.settings
    with db.begin():
        cv_student(db, school_slug, token, settings)
        return image_preview(request_dataset(request), asset_id, "train")


def image_preview(registry, asset_id, split):
    unavailable = AccessError(
        404, "CV_PREVIEW_UNAVAILABLE", "Image preview unavailable."
    )
    try:
        row = registry.by_id.get(asset_id)
        if row is None or row["split"] != split:
            raise unavailable
        with registry.resolve_asset(row).open("rb") as stream:
            payload = stream.read(MAX_SOURCE_IMAGE_BYTES + 1)
        if (
            len(payload) > MAX_SOURCE_IMAGE_BYTES
            or not payload.startswith(b"\xff\xd8\xff")
            or hashlib.sha256(payload).hexdigest() != row["sha256"]
        ):
            raise unavailable
        if len(payload) > MAX_PREVIEW_BYTES:
            from PIL import Image

            with Image.open(BytesIO(payload), formats=["JPEG"]) as thumbnail:
                thumbnail.thumbnail((320, 320), Image.Resampling.LANCZOS)
                with BytesIO() as preview:
                    thumbnail.convert("RGB").save(preview, format="JPEG", quality=85)
                    payload = preview.getvalue()
            if len(payload) > MAX_PREVIEW_BYTES:
                raise unavailable
    except (DatasetContractError, ImportError, OSError):
        raise unavailable from None
    return {
        "asset_id": asset_id,
        "media_type": "image/jpeg",
        "base64": base64.b64encode(payload).decode("ascii"),
    }


def cv_student(db, slug, token, settings):
    preview = db.info.get("full_journey_preview") and slug == PREVIEW_SCHOOL_SLUG
    team = db.info.get("team_testing") and slug == TEAM_TESTING_SCHOOL_SLUG
    hosted_team = db.info.get("hosted_team_testing") and slug == settings.hosted_demo_school_slug
    if not (settings.cv_internal_preview_enabled and (preview or team or hosted_team)):
        raise AccessError(
            404, "CV_ACTIVITY_UNAVAILABLE", "This learning activity is not available."
        )
    student = principal(db, slug, token)
    if team or hosted_team:
        require_world_access(db, student, "visual_intelligence")
    bind_cv_membership(db, student.membership.id)
    return student


def require_cv_station(db, student, station):
    if db.info.get("team_testing") or db.info.get("hosted_team_testing"):
        require_previous_station(station, completed_stations(db, student))


def dataset(settings):
    if settings.cv_dataset_root is None:
        raise AccessError(
            503, "CV_STORAGE_NOT_CONFIGURED", "T05 dataset storage is not configured."
        )
    try:
        return DatasetRegistry(settings.cv_dataset_root)
    except (DatasetContractError, OSError):
        raise AccessError(
            503, "CV_DATASET_UNAVAILABLE", "The T05 dataset is unavailable."
        ) from None


def request_dataset(request: Request):
    registry = getattr(request.app.state, "cv_dataset_registry", None)
    if registry is not None:
        return registry
    return dataset(request.app.state.settings)


@router.get("/status")
def get_status(
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        settings = request.app.state.settings
        cv_student(db, school_slug, token, settings)
        registry = request_dataset(request)
        if settings.cv_model_dir is None:
            raise AccessError(
                503, "CV_STORAGE_NOT_CONFIGURED", "CV model storage is not configured."
            )
        thumbnails = {}
        for row in registry.rows:
            if row["split"] == "train":
                thumbnails.setdefault(row["category_id"], row["asset_id"])
        return {"available": True, "thumbnails": thumbnails}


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
        student = cv_student(db, school_slug, token, settings)
        require_cv_station(
            db, student,
            "vi-train-model" if data.selection_mode == "balanced" else "why-ai-makes-mistakes",
        )
        manager = getattr(request.app.state, "cv_training_manager", None)
        if manager is None:
            raise AccessError(
                503, "CV_SERVICE_UNAVAILABLE", "The training service is unavailable."
            )
        if settings.cv_dataset_root is None or settings.cv_model_dir is None:
            raise AccessError(
                503,
                "CV_STORAGE_NOT_CONFIGURED",
                "T07 private storage is not configured.",
            )
        try:
            registry = request_dataset(request)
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
                409,
                "CV_DATASET_INVALID",
                "The selected images do not match the T05 dataset.",
            ) from None

        run_id = data.operation_id or uuid4()
        inserted = db.scalar(
            insert(CVTrainingRun)
            .values(
                id=run_id,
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
            .on_conflict_do_nothing(index_elements=["id"])
            .returning(CVTrainingRun.id)
        )
        row = _owned_run(db, student, run_id)
        member_id = student.membership.id
        if inserted is None:
            if (
                row.category_id != data.category_id
                or row.selection_mode != data.selection_mode
                or row.selected_asset_ids != list(selection.selected_asset_ids)
            ):
                raise AccessError(
                    409, "EVENT_CONFLICT", "This training request was already used."
                )
            return _view(row)

    try:
        manager.submit(run_id, member_id)
    except CVTrainingQueueFull:
        with db.begin():
            bind_cv_membership(db, member_id)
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
            bind_cv_membership(db, member_id)
            row = db.get(CVTrainingRun, run_id)
            if row is not None and row.status == "queued":
                row.status = "failed"
                row.stage = "failed"
                row.error = {"code": "WORKER_UNAVAILABLE"}
                row.completed_at = datetime.now(UTC)
        raise AccessError(
            503, "CV_SERVICE_UNAVAILABLE", "The training service is unavailable."
        ) from None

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
        student = cv_student(db, school_slug, token, request.app.state.settings)
        row = _owned_run(db, student, run_id)
        manager = getattr(request.app.state, "cv_training_manager", None)
        if (
            row.status in {"queued", "running"}
            and (manager is None or not manager.is_active(run_id))
            and (datetime.now(UTC) - row.created_at).total_seconds() > 5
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
        student = cv_student(db, school_slug, token, request.app.state.settings)
        row = _owned_run(db, student, run_id)
        if row.status not in {"queued", "running"}:
            raise AccessError(
                409, "CV_RUN_NOT_CANCELLABLE", "This training run has finished."
            )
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
        student = cv_student(db, school_slug, token, request.app.state.settings)
        row = _owned_run(db, student, run_id)
        if row.status != "completed" or row.result is None:
            raise AccessError(
                409, "CV_RESULT_NOT_READY", "Training results are not ready."
            )
        result = {
            key: value for key, value in row.result.items() if key != "artifact_path"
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


@router.get("/runs")
def list_runs(
    school_slug: SchoolSlug, token: SessionToken, db: Database, request: Request
):
    with db.begin():
        student = cv_student(db, school_slug, token, request.app.state.settings)
        member = student.membership
        following = db.scalars(
            select(CVTrainingRun)
            .where(
                CVTrainingRun.membership_id == member.id,
                CVTrainingRun.school_id == member.school_id,
                CVTrainingRun.classroom_id == member.classroom_id,
            )
            .order_by(CVTrainingRun.created_at.desc())
            .limit(30)
        )
        return {"runs": [_view(row) for row in following]}


@router.get("/runs/{run_id}/errors/{asset_id}/preview")
def get_error_preview(
    run_id: UUID,
    asset_id: AssetId,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    settings = request.app.state.settings
    with db.begin():
        student = cv_student(db, school_slug, token, settings)
        row = _owned_run(db, student, run_id)
        if row.status != "completed" or not any(
            item["asset_id"] == asset_id and item["correct"] is False
            for item in (row.result or {}).get("predictions", [])
        ):
            raise AccessError(
                404, "CV_PREVIEW_UNAVAILABLE", "Image preview unavailable."
            )
        registry = request_dataset(request)
        if registry.manifest_sha256 != row.manifest_sha256:
            raise AccessError(
                404, "CV_PREVIEW_UNAVAILABLE", "Image preview unavailable."
            )
        return image_preview(registry, asset_id, "test")
