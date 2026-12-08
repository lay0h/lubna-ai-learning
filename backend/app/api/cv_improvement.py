"""T08 comparison API over completed, membership-scoped T07 runs."""

from uuid import uuid4

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.cv import cv_student, require_cv_station
from app.database.cv_comparisons import CVRunComparison
from app.database.cv_training import CVTrainingRun
from app.schemas.cv_improvement import CreateCVComparison
from app.services.access_errors import AccessError
from app.services.cv_improvement import CVComparisonError, compare_run_records

router = APIRouter(
    prefix="/v1/schools/{school_slug}/cv", tags=["T08 model improvement"]
)


@router.post("/comparisons", status_code=201)
def create_comparison(
    data: CreateCVComparison,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    """Persist a comparison only when two completed runs share fixed evaluation."""
    if len(data.rationale.strip()) < 8:
        raise AccessError(
            422,
            "CV_COMPARISON_RATIONALE_REQUIRED",
            "Explain the data change in at least eight characters.",
        )
    if data.v1_run_id == data.v2_run_id:
        raise AccessError(
            422, "CV_COMPARISON_RUNS_NOT_DISTINCT", "Choose two different model runs."
        )
    with db.begin():
        student = cv_student(db, school_slug, token, request.app.state.settings)
        require_cv_station(db, student, "why-ai-makes-mistakes")
        member = student.membership
        runs = db.scalars(
            select(CVTrainingRun)
            .where(
                CVTrainingRun.id.in_((data.v1_run_id, data.v2_run_id)),
                CVTrainingRun.school_id == member.school_id,
                CVTrainingRun.classroom_id == member.classroom_id,
                CVTrainingRun.membership_id == member.id,
            )
            .order_by(CVTrainingRun.id)
            .with_for_update()
        )
        by_id = {row.id: row for row in runs}
        if len(by_id) != 2:
            raise AccessError(404, "CV_RUN_NOT_FOUND", "A training run is unavailable.")
        v1, v2 = by_id[data.v1_run_id], by_id[data.v2_run_id]
        prior = db.scalar(
            select(CVRunComparison).where(
                CVRunComparison.school_id == member.school_id,
                CVRunComparison.classroom_id == member.classroom_id,
                CVRunComparison.membership_id == member.id,
                CVRunComparison.v1_run_id == v1.id,
                CVRunComparison.v2_run_id == v2.id,
            )
        )
        if prior is not None:
            if (
                prior.change_type != data.change_type
                or prior.rationale != data.rationale.strip()
            ):
                raise AccessError(
                    409, "CV_COMPARISON_INVALID", "This comparison already exists."
                )
            return view(prior)
        try:
            comparison = compare_run_records(v1, v2, change_type=data.change_type)
        except CVComparisonError as exc:
            raise AccessError(409, "CV_COMPARISON_INVALID", str(exc)) from None
        if not comparison["training_data_change"]["changed"]:
            raise AccessError(
                409,
                "CV_COMPARISON_NO_DATA_CHANGE",
                "The two runs must use different training examples.",
            )
        if not comparison["comparable"]:
            raise AccessError(
                409,
                "CV_COMPARISON_INVALID",
                "Evaluation partitions or settings differ.",
            )
        record = CVRunComparison(
            id=uuid4(),
            school_id=member.school_id,
            classroom_id=member.classroom_id,
            membership_id=member.id,
            v1_run_id=v1.id,
            v2_run_id=v2.id,
            change_type=data.change_type,
            rationale=data.rationale.strip(),
            comparison=comparison,
        )
        db.add(record)
        db.flush()
        return view(record)


def view(record):
    return {
        "comparison_id": str(record.id),
        "change_type": record.change_type,
        "rationale": record.rationale,
        **record.comparison,
    }
