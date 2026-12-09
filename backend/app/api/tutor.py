from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, StringConstraints
from sqlalchemy import exists, select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import lesson_world, principal, scoped_rows
from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.services.access_errors import AccessError
from app.services.micro_evidence import bind_student_assessment
from app.services.tutor import respond

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/tutor/v1", tags=["T04 preview"]
)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)
    ]
    world: (
        Literal[
            "discover_ai",
            "visual_intelligence",
            "language_lab",
            "ai_detective",
            "prompt_lab",
        ]
        | None
    ) = None
    turn_id: UUID | None = None


def _unit_open(row):
    # The Language Lab entry question is journey metadata, not a lesson.
    if row.lesson == "language-journey":
        return False
    if not row.completed:
        return True
    # Discovery and Language Lab retain completion credit while a replay is open.
    state = row.visual_plan or {}
    if row.scene == "visual":
        return state.get("index", 0) < len(state.get("steps", []))
    return state.get("run", 1) > 1 and row.scene != "complete"


def _reviewed_mode(db, student):
    # The server has saved checkpoints, not a live browser activity flag. Refuse
    # assistance while an unfinished unit or independent round can be resumed.
    unfinished = [row.lesson for row in scoped_rows(db, student).values() if _unit_open(row)]
    if any(lesson_world(lesson) == "ai_detective" for lesson in unfinished):
        return "active_investigation"
    if unfinished:
        return "independent_assessment"
    if bind_student_assessment(db, student, required=False):
        member = student.membership
        attempted = exists().where(
            MicroEvent.school_id == MicroAssignment.school_id,
            MicroEvent.membership_id == MicroAssignment.membership_id,
            MicroEvent.assignment_id == MicroAssignment.id,
            MicroEvent.kind == "attempt",
        )
        if db.scalar(select(exists().where(
            MicroAssignment.school_id == member.school_id,
            MicroAssignment.classroom_id == member.classroom_id,
            MicroAssignment.membership_id == member.id,
            ~attempted,
        ))):
            return "independent_assessment"
    return "general_learning"


@router.post("/question")
def ask(
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    data: Question,
    request: Request,
):
    settings = request.app.state.settings
    research = getattr(settings, "t04_reviewed_rag_student_id", None) is not None
    with db.begin():
        student = principal(db, school_slug, token)
        if research:
            if not settings.allows_reviewed_rag_for(school_slug, student.account.id, student.account.username_key):
                raise AccessError(403, "ACCESS_DENIED", "Reviewed RAG is restricted to the authorized adult.")
            mode = _reviewed_mode(db, student)
    if research:
        if mode != "general_learning":
            return {
                "version": 1,
                "answer": "كمّل النشاط أول، وبعدها اسألني عن أي فكرة ودّك نفهمها سوا.",
                "source": None,
                "sources": [],
                "turn_id": None,
                "mode": mode,
            }
        if settings.t04_hosted_mode == "reviewed" and data.question not in settings.t04_reviewed_rag_hosted_questions:
            return {
                "version": 1,
                "action": "question_not_approved",
                "answer": "هذي الجلسة لأسئلة المراجعة. جرّب سؤال من القائمة المعتمدة.",
                "source": None,
                "sources": [],
                "turn_id": None,
                "mode": "fallback",
            }
        reviewed = getattr(request.app.state, "reviewed_tutor", None)
        if reviewed is None:
            raise AccessError(503, "CONNECTION_ERROR", "The reviewed tutor is unavailable.")
        return reviewed.respond(
            question=data.question,
            world=data.world,
            session_token=str(student.session.id),
            turn_id=data.turn_id,
            mode=mode,
        )
    return respond(
        data.question,
        data.world,
        settings.t04_local_model_port,
        hosted=(
            settings
            if settings.hosted_team_testing and settings.t04_hosted_mode == "provider"
            else None
        ),
    )
