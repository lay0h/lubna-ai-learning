"""Classroom world access from saved completions and teacher approval events."""

from itertools import pairwise
from uuid import uuid4

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert

from app.database.learning import LessonProgress
from app.database.teacher import TeacherEvent
from app.services.access_errors import AccessError
from app.services.journey_rewards import WORLDS

FIRST_WORLD = next(iter(WORLDS))
STATION_WORLDS = {
    station: world for world, reward in WORLDS.items() for station in reward.stations
}
NEXT_WORLD = dict(pairwise(WORLDS))
LOCK_CODES = {
    "locked": "WORLD_PREREQUISITES_REQUIRED",
    "pending": "TEACHER_APPROVAL_REQUIRED",
    "rejected": "TEACHER_APPROVAL_REJECTED",
    "unavailable": "TEACHER_CONTROLS_UNAVAILABLE",
}


def managed(db):
    # The integrated journey starts with short Discovery. Retain the standalone
    # reference activities and the isolated preview used for development.
    settings = db.info["settings"]
    return settings.discovery_student_flow and not settings.full_journey_preview


def ready(db):
    if "world_approvals_ready" not in db.info:
        db.info["world_approvals_ready"] = db.scalar(
            text("SELECT to_regclass('lubna.uq_teacher_world_request') IS NOT NULL")
        )
    return db.info["world_approvals_ready"]


def completed_stations(db, student):
    member = student.membership
    return set(db.scalars(select(LessonProgress.lesson).where(
        LessonProgress.school_id == member.school_id,
        LessonProgress.classroom_id == member.classroom_id,
        LessonProgress.membership_id == member.id,
        LessonProgress.completed.is_(True),
    )))


def world_states(db, student, completed, *, enqueue=False):
    if not managed(db):
        return {}

    member = student.membership
    learner_id = str(member.id)
    available = ready(db)
    events = ()
    if available and completed.issuperset(WORLDS[FIRST_WORLD].stations):
        db.execute(
            text("SELECT set_config('lubna.progression_membership', :member, true)"),
            {"member": learner_id},
        )
        events = list(db.scalars(select(TeacherEvent).where(
            TeacherEvent.school_id == member.school_id,
            TeacherEvent.classroom_id == member.classroom_id,
            TeacherEvent.payload["scope"].astext == "world",
            TeacherEvent.payload["student_id"].astext == learner_id,
        )))
    requests = {
        (event.payload["from_world"], event.payload["to_world"]): str(event.event_id)
        for event in events if event.kind == "approval-requested"
    }
    decisions = {
        (event.payload["approval_id"], event.payload["from_world"], event.payload["to_world"]):
        "open" if event.kind == "approval-approved" else "rejected"
        for event in events if event.kind in {"approval-approved", "approval-rejected"}
    }
    states = {FIRST_WORLD: "open"}
    for previous, target in NEXT_WORLD.items():
        if states[previous] != "open" or not completed.issuperset(WORLDS[previous].stations):
            states[target] = "locked"
            continue
        if not available:
            states[target] = "unavailable"
            continue
        request_id = requests.get((previous, target))
        states[target] = decisions.get((request_id, previous, target), "pending")
        if enqueue and request_id is None:
            db.execute(insert(TeacherEvent).values(
                event_id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                kind="approval-requested", payload={
                    "scope": "world", "student_id": learner_id,
                    "from_world": previous, "to_world": target,
                },
            ).on_conflict_do_nothing())
    return states


def require_world_access(db, student, world):
    if world in (None, FIRST_WORLD) or not managed(db):
        return
    state = world_states(db, student, completed_stations(db, student))[world]
    if reason := LOCK_CODES.get(state):
        raise AccessError(503 if state == "unavailable" else 403, reason, "This world is locked.")


def record_station_completion(db, student, lesson):
    """Publish the transition in the same transaction as its final completion."""
    if STATION_WORLDS.get(lesson) not in NEXT_WORLD or not managed(db) or not ready(db):
        return
    # Concurrent completions of different stations must see each other's saved rows.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:membership, 1))"),
        {"membership": str(student.membership.id)},
    )
    db.flush()
    world_states(db, student, completed_stations(db, student), enqueue=True)
