"""Project persisted T15 attempts into T13's existing evidence contract."""

from sqlalchemy import and_, select

from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.services.adaptive_learning import LearningEvidence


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
        content, outcome = assignment.content, event.outcome
        yield LearningEvidence(
            event_id=f"t15:{event.event_id}",
            membership_id=str(member.id),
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
        )
