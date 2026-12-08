"""Synthetic progress reset for the loopback-only Full Journey Preview."""

from fastapi import APIRouter, Request
from sqlalchemy import delete, select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal, scoped
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.database.models import PREVIEW_SCHOOL_SLUG
from app.services.access_errors import AccessError

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/preview",
    tags=["Local synthetic journey preview"],
)


@router.post("/reset")
def reset_progress(
    request: Request, school_slug: SchoolSlug, token: SessionToken, db: Database
):
    if (
        not db.info.get("full_journey_preview")
        or school_slug != PREVIEW_SCHOOL_SLUG
        or request.client is None
        or request.client.host not in {"127.0.0.1", "::1", "localhost", "testclient"}
    ):
        raise AccessError(404, "PREVIEW_UNAVAILABLE", "Local journey preview is disabled.")

    with db.begin():
        student = principal(db, school_slug, token)
        identity = scoped(student)
        progress_ids = select(LessonProgress.id).where(*identity)
        db.execute(
            delete(ActivityAttempt).where(
                ActivityAttempt.school_id == student.membership.school_id,
                ActivityAttempt.progress_id.in_(progress_ids),
            )
        )
        db.execute(
            delete(ActivityHint).where(
                ActivityHint.school_id == student.membership.school_id,
                ActivityHint.progress_id.in_(progress_ids),
            )
        )
        db.execute(delete(LessonProgress).where(*identity))

    store = getattr(request.app.state, "discovery_preview", None)
    if store is not None:
        owner = tuple(
            map(
                str,
                (
                    student.membership.school_id,
                    student.membership.classroom_id,
                    student.membership.id,
                ),
            )
        )
        store.reset_owner(owner)
    return {"reset": True, "worlds": "synthetic-preview"}
