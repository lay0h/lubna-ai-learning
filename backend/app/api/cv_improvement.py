"""T08 comparison API over completed, membership-scoped T07 runs."""

from uuid import uuid4

from fastapi import APIRouter, Request

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.database.cv_comparisons import CVRunComparison
from app.database.cv_training import CVTrainingRun
from app.schemas.cv_improvement import CreateCVComparison
from app.services.access_errors import AccessError
from app.services.cv_improvement import CVComparisonError, compare_run_records

router = APIRouter(prefix="/v1/schools/{school_slug}/cv", tags=["T08 model improvement"])

@router.post("/comparisons", status_code=201)
def create_comparison(data: CreateCVComparison, school_slug: SchoolSlug, token: SessionToken, db: Database, request: Request):
    """Persist a comparison only when two completed runs share fixed evaluation."""
    if not request.app.state.settings.cv_student_enabled:
        raise AccessError(404, "CV_ACTIVITY_UNAVAILABLE", "This learning activity is not available.")
    if data.change_type == "class_balance":
        raise AccessError(
            409,
            "CV_CLASS_BALANCE_UNSUPPORTED",
            "T07 currently requires an equal number of training images per class. Class-balance experiments need an approved T07 contract change.",
        )
    if len(data.rationale.strip()) < 8:
        raise AccessError(422, "CV_COMPARISON_RATIONALE_REQUIRED", "Explain the data change in at least eight characters.")
    if data.v1_run_id == data.v2_run_id:
        raise AccessError(422, "CV_COMPARISON_RUNS_NOT_DISTINCT", "Choose two different model runs.")
    with db.begin():
        student = principal(db, school_slug, token)
        member = student.membership
        def owned(run_id):
            return db.query(CVTrainingRun).filter(
                CVTrainingRun.id == run_id,
                CVTrainingRun.school_id == member.school_id,
                CVTrainingRun.classroom_id == member.classroom_id,
                CVTrainingRun.membership_id == member.id,
            ).one_or_none()
        v1, v2 = owned(data.v1_run_id), owned(data.v2_run_id)
        if v1 is None or v2 is None:
            raise AccessError(404, "CV_RUN_NOT_FOUND", "A training run is unavailable.")
        try:
            comparison = compare_run_records(v1, v2)
        except CVComparisonError as exc:
            raise AccessError(409, "CV_COMPARISON_INVALID", str(exc)) from None
        if not comparison["training_data_change"]["changed"]:
            raise AccessError(409, "CV_COMPARISON_NO_DATA_CHANGE", "The two runs must use different training examples.")
        record = CVRunComparison(
            id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
            membership_id=member.id, v1_run_id=v1.id, v2_run_id=v2.id,
            change_type=data.change_type, rationale=data.rationale.strip(), comparison=comparison,
        )
        db.add(record)
        db.flush()
        return {"comparison_id": str(record.id), "change_type": record.change_type,
                "rationale": record.rationale, **comparison}
