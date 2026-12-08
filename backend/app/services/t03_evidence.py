"""Private, read-only projection of the T03 ledger for in-process consumers."""

from collections import Counter
from datetime import datetime
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import and_, false, null, select, true, union_all
from sqlalchemy.orm import Session

from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.database.models import School
from app.services.access import Principal
from app.services.access_errors import AccessError
from app.services.t03_skill_catalog import activity_skills

ActivityType = Literal[
    "teaching",
    "practice",
    "formative-assessment",
    "independent-assessment",
    "unclassified",
]


class LearningEvent(BaseModel):
    event_id: str
    membership_id: str
    lab_id: str
    lesson_id: str
    activity_id: str
    curriculum_version: str
    question_version: str | None
    challenge_id: str
    objective_id: str | None
    objective_ids: tuple[str, ...]
    skill_id: str | None
    subskill_id: str | None
    rubric_version: str | None
    difficulty: Literal[1, 2, 3] | None
    activity_type: ActivityType
    evidence_kind: Literal["formative", "independent", "ungraded"]
    attempt_index: int | None
    correct: bool | None
    hints_used: int
    assistance: tuple[str, ...]
    timestamp: datetime
    response_duration_ms: int | None
    part: str | None
    run: int | None

    def t13_v1(self) -> dict | None:
        """Return arguments for the T13 branch's LearningEvidence, when complete."""
        if (
            self.correct is None
            or self.difficulty is None
            or not self.skill_id
            or not self.objective_id
            or not self.rubric_version
            or not self.attempt_index
        ):
            return None
        fields = {
            "event_id",
            "membership_id",
            "lab_id",
            "activity_id",
            "challenge_id",
            "skill_id",
            "objective_id",
            "rubric_version",
            "difficulty",
            "attempt_index",
            "correct",
            "hints_used",
            "timestamp",
            "evidence_kind",
        }
        return {"schema_version": 1, **self.model_dump(include=fields)}


class ProgressEvidence(BaseModel):
    lesson_id: str
    progress_release: str
    checkpoint: str
    revision: int
    lesson_completed: bool
    updated_at: datetime


class HintEvent(BaseModel):
    event_id: str
    lesson_id: str
    challenge_id: str
    index: int
    timestamp: datetime


class EvidenceSnapshot(BaseModel):
    schema_version: Literal[1] = 1
    membership_id: str
    progress: tuple[ProgressEvidence, ...] = ()
    events: tuple[LearningEvent, ...] = ()
    hints: tuple[HintEvent, ...] = ()
    exposed_challenge_ids: tuple[str, ...] = ()
    unmapped_event_count: int = 0


def _read_ledger(db: Session, member):
    progress = (
        select(
            LessonProgress.id,
            LessonProgress.lesson,
            LessonProgress.release,
            LessonProgress.scene,
            LessonProgress.revision,
            LessonProgress.completed,
            LessonProgress.updated_at,
            LessonProgress.school_id,
        )
        .join(School, School.id == LessonProgress.school_id)
        .where(
            LessonProgress.school_id == member.school_id,
            LessonProgress.classroom_id == member.classroom_id,
            LessonProgress.membership_id == member.id,
            School.preview_only.is_(False),
        )
        .cte("scoped_progress")
    )

    def rows(model, *, is_hint):
        return select(
            model.progress_id,
            model.event_id,
            model.item,
            model.created_at,
            (null() if is_hint else model.activity).label("activity"),
            (null() if is_hint else model.response).label("response"),
            (null() if is_hint else model.correct).label("correct"),
            (model.hint_index if is_hint else null()).label("hint_index"),
            (true() if is_hint else false()).label("is_hint"),
        ).join(
            progress,
            and_(
                progress.c.id == model.progress_id,
                progress.c.school_id == model.school_id,
            ),
        )

    events = union_all(
        rows(ActivityAttempt, is_hint=False), rows(ActivityHint, is_hint=True)
    ).subquery()
    return db.execute(
        select(*progress.c, *events.c)
        .outerjoin(events, events.c.progress_id == progress.c.id)
        .order_by(
            events.c.created_at,
            events.c.is_hint.desc(),
            events.c.event_id,
            progress.c.id,
        )
    ).all()


_ACTIVITY_TYPES = {
    "teaching",
    "practice",
    "formative-assessment",
    "independent-assessment",
}
_ASSISTANCE = {"authored_explanation", "authored_hint", "prior_practice_feedback"}


def _integer(value, minimum=0):
    return value if type(value) is int and value >= minimum else None


def _project(rows, membership_id: str) -> EvidenceSnapshot:
    progress = {}
    events = []
    hint_events = []
    exposed = set()
    unmapped = 0
    attempts = Counter()
    hints = Counter()
    for row in rows:
        if row.id not in progress:
            progress[row.id] = ProgressEvidence(
                lesson_id=row.lesson,
                progress_release=row.release,
                checkpoint=row.scene,
                revision=row.revision,
                lesson_completed=row.completed,
                updated_at=row.updated_at,
            )
        if row.event_id is None:
            continue
        if row.is_hint:
            # T12 prefixes the item with the station activity ID.
            hints[row.id, row.item] += 1
            hint_events.append(
                HintEvent(
                    event_id=f"t03-hint:{row.id}:{row.event_id}",
                    lesson_id=row.lesson,
                    challenge_id=f"{row.lesson}:{row.item.rsplit(':', 1)[-1]}",
                    index=row.hint_index,
                    timestamp=row.created_at,
                )
            )
            continue

        response = row.response
        if not isinstance(response, dict):
            unmapped += 1
            continue
        version = response.get("curriculumVersion", row.release)
        if not isinstance(version, str):
            unmapped += 1
            continue
        mapping = activity_skills(row.lesson, row.activity, row.release, version)
        if mapping is None or response.get("schemaVersion", 1) not in (1, 2):
            unmapped += 1
            continue

        for item in response.get("assignedItems", []):
            exposed.add(f"{row.lesson}:{item}")
        challenge_id = f"{row.lesson}:{row.item}"
        part = response.get("part")
        kind = response.get("activityType", "").replace("_", "-")
        if mapping.legacy_kind:
            kind = (
                "independent-assessment"
                if mapping.legacy_kind == "independent"
                else "practice"
            )
        kind = kind if kind in _ACTIVITY_TYPES else "unclassified"
        objective = response.get("objectiveId")
        if objective is None:
            objective = mapping.primary_objective or (
                mapping.objectives[0] if len(mapping.objectives) == 1 else None
            )
        objective = objective if objective in mapping.objectives else None
        objectives = (objective,) if objective else ()
        if objective and mapping.primary_objective and response.get("objectiveIds"):
            objectives = tuple(
                key for key in mapping.objectives if key in response["objectiveIds"]
            )
        assist = tuple(
            value for value in response.get("assistance", []) if value in _ASSISTANCE
        )
        hint_count = max(
            _integer(response.get("hintCount")) or 0,
            hints[row.id, row.item] + hints[row.id, f"{row.activity}:{row.item}"],
        )
        attempt = _integer(response.get("attemptNumber"), 1)
        evidence_kind = "ungraded"
        if row.correct is not None:
            key = (row.id, row.activity, row.item, part)
            attempts[key] += 1
            attempt = max(attempt or 1, attempts[key])
            exposed.add(challenge_id)
            independent = (
                kind == "independent-assessment"
                and (
                    response.get("independent") is True
                    or mapping.legacy_kind == "independent"
                )
                and attempt == 1
                and not hint_count
                and not assist
            )
            evidence_kind = "independent" if independent else "formative"
        difficulty = mapping.difficulty
        if mapping.curriculum_version == "1.1.0" and row.item in (
            "mix-yellow",
            "mix-cyan",
            "mix-white",
        ):
            # Same RGB items and tolerance as the mapped T13 reference release.
            difficulty = 1
        events.append(
            LearningEvent(
                event_id=f"t03:{row.id}:{row.event_id}",
                membership_id=membership_id,
                lab_id=mapping.lab_id,
                lesson_id=row.lesson,
                activity_id=row.activity,
                curriculum_version=version,
                question_version=response.get("questionVersion"),
                challenge_id=challenge_id,
                objective_id=objective,
                objective_ids=objectives,
                skill_id=mapping.skill_for(objective) if objective else None,
                subskill_id=response.get("subskillId"),
                rubric_version=mapping.scoring_version,
                difficulty=difficulty,
                activity_type=kind,
                evidence_kind=evidence_kind,
                attempt_index=attempt,
                correct=row.correct,
                hints_used=hint_count,
                assistance=assist,
                timestamp=row.created_at,
                response_duration_ms=_integer(response.get("responseDurationMs")),
                part=part,
                run=_integer(response.get("run", response.get("sessionNumber")), 1),
            )
        )
    return EvidenceSnapshot(
        membership_id=membership_id,
        progress=tuple(sorted(progress.values(), key=lambda row: row.lesson_id)),
        events=tuple(events),
        hints=tuple(hint_events),
        exposed_challenge_ids=tuple(sorted(exposed)),
        unmapped_event_count=unmapped,
    )


def read_student_evidence(db: Session, student: Principal) -> EvidenceSnapshot:
    """Use a freshly authenticated T01 student principal in the request transaction."""
    if student.membership.role != "student" or student.account.role != "student":
        raise AccessError(403, "ACCESS_DENIED", "Student evidence is unavailable.")
    if db.info.get("full_journey_preview") or db.info.get("preview_mode"):
        raise AccessError(
            404, "PREVIEW_UNAVAILABLE", "Adaptive evidence is unavailable in preview."
        )
    return _project(_read_ledger(db, student.membership), str(student.membership.id))


def read_classroom_student_evidence(db: Session, teacher: Principal, member) -> EvidenceSnapshot:
    """Read the same evidence for an active learner in a teacher's selected class."""
    room = teacher.membership
    if (
        teacher.account.role != "teacher"
        or room.role != "teacher"
        or member.role != "student"
        or member.ended_at is not None
        or member.school_id != room.school_id
        or member.classroom_id != room.classroom_id
        or db.info.get("preview_mode")
    ):
        raise AccessError(403, "ACCESS_DENIED", "Student evidence is unavailable.")
    return _project(_read_ledger(db, member), str(member.id))
