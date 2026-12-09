"""Project persisted T15 attempts into T13's existing evidence contract."""

from sqlalchemy import and_, exists, select, text

from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.database.models import StudentInterest
from app.database.teacher import TeacherEvent
from app.services.access_errors import AccessError
from app.services.adaptive_learning import DifficultyBounds, LearningEvidence


def assessment_available(db):
    if db.info.get("preview_mode") or db.info.get("full_journey_preview"):
        return False
    return db.scalar(text(
        "SELECT to_regclass('lubna.micro_assignments') IS NOT NULL "
        "AND to_regclass('lubna.micro_events') IS NOT NULL"
    ))


def bind_student_assessment(db, student, *, required=True):
    if db.info.get("preview_mode") or db.info.get("full_journey_preview"):
        raise AccessError(404, "PREVIEW_UNAVAILABLE", "Assessment is unavailable in preview.")
    member = student.membership
    db.execute(
        text("SELECT set_config('lubna.adaptive_membership', :member, true)"),
        {"member": str(member.id)},
    )
    available = assessment_available(db)
    if required and not available:
        raise AccessError(503, "ASSESSMENT_UNAVAILABLE", "Assessment is unavailable.")
    return available


def classroom_bounds(db, member, settings, available):
    if available:
        payload = db.scalar(
            select(TeacherEvent.payload)
            .where(
                TeacherEvent.school_id == member.school_id,
                TeacherEvent.classroom_id == member.classroom_id,
                TeacherEvent.kind == "bounds-set",
            )
            .order_by(TeacherEvent.sequence.desc())
            .limit(1)
        )
        if payload:
            return DifficultyBounds(**payload["after"])
    return settings.adaptive_classroom_bounds.get(member.classroom_id, DifficultyBounds())


def preferred_theme(db, student, requested):
    if requested is not None:
        return requested
    sports = db.scalar(select(exists().where(
        StudentInterest.school_id == student.membership.school_id,
        StudentInterest.student_id == student.account.id,
        StudentInterest.interest_key == "sports",
    )))
    return "football" if sports else None


def assignment_scope(member):
    return (
        MicroAssignment.school_id == member.school_id,
        MicroAssignment.classroom_id == member.classroom_id,
        MicroAssignment.membership_id == member.id,
    )


def trusted_events(db, member, skill_id):
    pairs = db.execute(
        select(MicroAssignment, MicroEvent)
        .join(
            MicroEvent,
            and_(
                MicroEvent.assignment_id == MicroAssignment.id,
                MicroEvent.school_id == MicroAssignment.school_id,
                MicroEvent.membership_id == MicroAssignment.membership_id,
            ),
        )
        .where(
            *assignment_scope(member),
            MicroAssignment.skill_id == skill_id,
            MicroEvent.kind == "attempt",
        )
        .order_by(MicroEvent.created_at, MicroEvent.event_id)
    )
    for assignment, event in pairs:
        yield learning_event(assignment, event)


def learning_event(assignment, event):
    content, outcome = assignment.content, event.outcome
    return LearningEvidence(
        event_id=f"t15:{event.event_id}",
        membership_id=str(assignment.membership_id),
        lab_id=content["lab_id"],
        activity_id=content["template_id"],
        challenge_id=f"t15:{assignment.fingerprint}",
        skill_id=assignment.skill_id,
        objective_id=content["objective_id"],
        rubric_version=f"{content['rubric_id']}:{content['rubric_version']}",
        difficulty=content["difficulty"],
        attempt_index=outcome["attempt_index"],
        correct=outcome["correct"],
        hints_used=outcome["hints_used"],
        timestamp=event.created_at,
        evidence_kind=outcome["evidence_kind"],
        support_key=outcome.get("support_key"),
    )
