"""T16 classroom reporting and audited decisions using the T01 session."""

from collections import defaultdict
from datetime import UTC, date, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from sqlalchemy import and_, func, select, text

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.adaptive import T15_SKILLS, estimate_skill, skill_uses_t03
from app.api.learning import journey_roadmap, release
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.database.models import Account, ClassroomMembership
from app.database.teacher import TeacherEvent
from app.services.access import authenticate
from app.services.access_errors import AccessError, classroom_not_found
from app.services.journey_rewards import WORLDS
from app.services.micro_evidence import assessment_available, learning_event
from app.services.t03_evidence import read_classroom_student_evidence
from app.services.world_progression import NEXT_WORLD

router = APIRouter(
    prefix="/v1/schools/{school_slug}/teacher/classrooms/{classroom_id}",
    tags=["T16 teacher dashboard"],
)
DEFAULT_BOUNDS = {"minimum": 1, "maximum": 2}
Level = Annotated[StrictInt, Field(ge=1, le=3)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Bounds(Input):
    minimum: Level
    maximum: Level


class Assignment(Input):
    lesson_id: Annotated[str, Field(min_length=1, max_length=64)]
    due_date: date | None = None


class Decision(Input):
    decision: Literal["approved", "rejected"]
    decision_id: UUID
    note: Annotated[str, Field(max_length=200)] = ""


def teacher_of(db, slug, token, classroom_id):
    teacher = authenticate(db, slug, token, datetime.now(UTC), role="teacher")
    if teacher.membership.classroom_id != classroom_id:
        raise classroom_not_found()
    db.execute(
        text(
            "SELECT set_config('lubna.teacher_classroom', :room, true), "
            "set_config('lubna.teacher_membership', :member, true)"
        ),
        {"room": str(classroom_id), "member": str(teacher.membership.id)},
    )
    return teacher


def classroom_scope(model, teacher):
    return (
        model.school_id == teacher.membership.school_id,
        model.classroom_id == teacher.membership.classroom_id,
    )


def lessons(settings):
    # Availability here only lists assignable content. The student API still
    # enforces prerequisites and its own transition authorization.
    return {
        node["id"]: {
            "title": node["title"],
            "world": world["title"],
            "world_id": world["id"],
        }
        for world in journey_roadmap(settings, {}, full_preview=True)
        for node in world["lessons"]
        if node["playable"]
    }


def performance(db, teacher, catalog):
    roster = (
        select(
            ClassroomMembership.id.label("member_id"),
            ClassroomMembership.school_id,
            ClassroomMembership.classroom_id,
            Account.display_name,
        )
        .join(
            Account,
            and_(
                Account.id == ClassroomMembership.account_id,
                Account.school_id == ClassroomMembership.school_id,
            ),
        )
        .where(
            *classroom_scope(ClassroomMembership, teacher),
            ClassroomMembership.role == "student",
            ClassroomMembership.ended_at.is_(None),
            Account.disabled_at.is_(None),
        )
        .cte("active_students")
    )
    progress = (
        select(
            LessonProgress.id,
            LessonProgress.school_id,
            LessonProgress.membership_id,
            LessonProgress.lesson,
            LessonProgress.release,
            LessonProgress.visual_plan.is_(None).label("uses_published_items"),
            LessonProgress.completed,
            LessonProgress.updated_at,
        )
        .join(
            roster,
            and_(
                roster.c.member_id == LessonProgress.membership_id,
                roster.c.school_id == LessonProgress.school_id,
                roster.c.classroom_id == LessonProgress.classroom_id,
            ),
        )
        .cte("class_progress")
    )
    # Count an actual first independent graded attempt per question. Exclude
    # practice, ungraded/free responses and assisted attempts.
    independent = (
        select(
            ActivityAttempt.progress_id,
            ActivityAttempt.correct,
            func.row_number()
            .over(
                partition_by=(ActivityAttempt.progress_id, ActivityAttempt.item),
                order_by=(ActivityAttempt.created_at, ActivityAttempt.event_id),
            )
            .label("attempt_order"),
        )
        .join(
            progress,
            and_(
                progress.c.id == ActivityAttempt.progress_id,
                progress.c.school_id == ActivityAttempt.school_id,
            ),
        )
        .where(
            ActivityAttempt.correct.is_not(None),
            ActivityAttempt.response["independent"].astext == "true",
            func.coalesce(ActivityAttempt.response["hintCount"].astext, "0") == "0",
            func.coalesce(ActivityAttempt.response["assistance"].astext, "[]") == "[]",
            ActivityAttempt.response["activityType"].astext.in_(
                ["independent-assessment", "independent_assessment"]
            ),
        )
        .subquery()
    )
    scores = (
        select(
            independent.c.progress_id,
            func.count().label("graded"),
            func.count().filter(independent.c.correct).label("correct"),
        )
        .where(independent.c.attempt_order == 1)
        .group_by(independent.c.progress_id)
        .subquery()
    )
    rubric_scores = (
        select(
            ActivityAttempt.progress_id,
            func.count(func.distinct(ActivityAttempt.item)).label("correct_items"),
        )
        .join(
            progress,
            and_(
                progress.c.id == ActivityAttempt.progress_id,
                progress.c.school_id == ActivityAttempt.school_id,
            ),
        )
        .where(ActivityAttempt.correct.is_(True))
        .group_by(ActivityAttempt.progress_id)
        .subquery()
    )
    rows = db.execute(
        select(
            roster.c.member_id,
            roster.c.display_name,
            *progress.c,
            scores.c.graded,
            scores.c.correct,
            rubric_scores.c.correct_items,
        )
        .outerjoin(progress, progress.c.membership_id == roster.c.member_id)
        .outerjoin(scores, scores.c.progress_id == progress.c.id)
        .outerjoin(rubric_scores, rubric_scores.c.progress_id == progress.c.id)
        .order_by(
            roster.c.display_name, roster.c.member_id, progress.c.updated_at.desc()
        )
    ).all()
    students = {}
    lesson_totals = {}
    published = release()
    for row in rows:
        student = students.setdefault(
            row.member_id,
            {
                "id": row.member_id,
                "name": row.display_name,
                "started": 0,
                "completed": 0,
                "mastered": 0,
                "mastery_recorded": 0,
                "graded": 0,
                "correct": 0,
                "lessons": [],
            },
        )
        if not row.id:
            continue
        meta = catalog.get(
            row.lesson, {"title": row.lesson, "world": None, "world_id": None}
        )
        # Short Discovery lessons share the release and lesson IDs of the original rubric.
        threshold = (
            published["lessons"].get(row.lesson, {}).get("threshold")
            if row.uses_published_items and row.release == published["version"]
            else None
        )
        graded, correct = row.graded or 0, row.correct or 0
        mastery = (
            (row.correct_items or 0) >= threshold
            if threshold is not None and row.completed
            else None
        )
        student["lessons"].append(
            {
                **meta,
                "id": row.lesson,
                "release": row.release,
                "completed": row.completed,
                "mastery": mastery,
                "graded": graded,
                "correct": correct,
                "updated_at": row.updated_at,
            }
        )
        for totals in (
            student,
            lesson_totals.setdefault(
                row.lesson,
                {
                    **meta,
                    "id": row.lesson,
                    "started": 0,
                    "completed": 0,
                    "mastered": 0,
                    "mastery_recorded": 0,
                    "graded": 0,
                    "correct": 0,
                },
            ),
        ):
            totals["started"] += 1
            totals["completed"] += int(row.completed)
            totals["mastered"] += int(mastery is True)
            totals["mastery_recorded"] += int(mastery is not None)
            totals["graded"] += graded
            totals["correct"] += correct
    roster_data = list(students.values())
    for student in roster_data:
        student["support"] = [
            {
                "id": lesson["id"],
                "title": lesson["title"],
                "independent_errors": lesson["graded"] - lesson["correct"],
            }
            for lesson in student["lessons"]
            if lesson["graded"] - lesson["correct"] >= 2
        ]
    total_slots = len(roster_data) * len(catalog)
    counted_complete = sum(
        1
        for student in roster_data
        for lesson in student["lessons"]
        if lesson["id"] in catalog and lesson["completed"]
    )
    world_totals = {}
    for key, meta in catalog.items():
        world = world_totals.setdefault(
            meta["world_id"],
            {
                "id": meta["world_id"],
                "title": meta["world"],
                "lessons": 0,
                "completed": 0,
                "mastered": 0,
                "mastery_recorded": 0,
                "lesson_ids": [],
            },
        )
        totals = lesson_totals.get(key, {})
        world["lessons"] += 1
        world["lesson_ids"].append(key)
        for count in ("completed", "mastered", "mastery_recorded"):
            world[count] += totals.get(count, 0)
    return {
        "students": roster_data,
        "lessons": list(lesson_totals.values()),
        "worlds": list(world_totals.values()),
        "summary": {
            "students": len(roster_data),
            "active": sum(row["started"] > 0 for row in roster_data),
            "completion_rate": counted_complete / total_slots if total_slots else None,
            "support_count": sum(bool(student["support"]) for student in roster_data),
            **{
                key: sum(row[key] for row in roster_data)
                for key in (
                    "completed",
                    "mastered",
                    "mastery_recorded",
                    "graded",
                    "correct",
                )
            },
        },
    }


def controls_available(db):
    return db.scalar(text("SELECT to_regclass('lubna.teacher_events') IS NOT NULL"))


def attach_assessment_estimates(db, teacher, students):
    if not students or not assessment_available(db):
        return
    by_id = {student["id"]: student for student in students}
    pairs = db.execute(
        select(MicroAssignment, MicroEvent).outerjoin(
            MicroEvent,
            and_(
                MicroEvent.assignment_id == MicroAssignment.id,
                MicroEvent.school_id == MicroAssignment.school_id,
                MicroEvent.membership_id == MicroAssignment.membership_id,
                MicroEvent.kind == "attempt",
            ),
        ).where(
            *classroom_scope(MicroAssignment, teacher),
            MicroAssignment.membership_id.in_(by_id),
        )
    )
    grouped = defaultdict(lambda: defaultdict(list))
    exposures = defaultdict(lambda: defaultdict(dict))
    for assignment, event in pairs:
        if assignment.skill_id not in T15_SKILLS:
            continue
        exposures[assignment.membership_id][assignment.skill_id][assignment.fingerprint] = assignment.created_at
        if event is not None:
            grouped[assignment.membership_id][assignment.skill_id].append(learning_event(assignment, event))
    if not grouped:
        return
    members = db.scalars(select(ClassroomMembership).where(
        *classroom_scope(ClassroomMembership, teacher),
        ClassroomMembership.id.in_(grouped),
        ClassroomMembership.role == "student",
        ClassroomMembership.ended_at.is_(None),
    ))
    for member in members:
        skills = grouped[member.id]
        snapshot = read_classroom_student_evidence(db, teacher, member) if any(
            skill_uses_t03(T15_SKILLS[key]) for key in skills
        ) else None
        estimates = []
        for key, events in sorted(skills.items()):
            skill = T15_SKILLS[key]
            state = estimate_skill(
                str(member.id), skill, snapshot, events, served=exposures[member.id][key].items()
            )
            estimates.append({
                "skill_id": key,
                "title": skill["titleAr"],
                "assessed_attempts": len(events),
                "independent_observations": state.independent_count,
                "mastery_probability": state.mastery if state.independent_count else None,
            })
        by_id[member.id]["assessment_skills"] = estimates


def teacher_events(db, teacher, *, lock=False):
    if not controls_available(db):
        raise AccessError(
            503, "TEACHER_CONTROLS_UNAVAILABLE", "Teacher controls are unavailable."
        )
    if lock:
        db.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:classroom, 0))"),
            {"classroom": str(teacher.membership.classroom_id)},
        )
    return db.scalars(
        select(TeacherEvent)
        .where(*classroom_scope(TeacherEvent, teacher))
        .order_by(TeacherEvent.sequence.desc())
    ).all()


def add_event(db, teacher, kind, payload, *, event_id=None):
    db.add(
        TeacherEvent(
            event_id=event_id or uuid4(),
            school_id=teacher.membership.school_id,
            classroom_id=teacher.membership.classroom_id,
            actor_membership_id=teacher.membership.id,
            kind=kind,
            payload=payload,
        )
    )


def current_bounds(events):
    return next(
        (event.payload["after"] for event in events if event.kind == "bounds-set"),
        DEFAULT_BOUNDS,
    )


def control_view(events, students, actors):
    bounds = current_bounds(events)
    learners = {str(student["id"]): student for student in students}
    names = {key: learner["name"] for key, learner in learners.items()}
    titles = {world["id"]: world["title"] for world in release()["worlds"]}
    decisions = {
        event.payload["approval_id"]
        for event in events
        if event.kind in {"approval-approved", "approval-rejected"}
    }
    requests = {
        str(event.event_id): event.payload
        for event in events
        if event.kind == "approval-requested"
    }
    pending = []
    for event in reversed(events):
        if event.kind != "approval-requested" or str(event.event_id) in decisions:
            continue
        payload = event.payload
        learner = learners.get(payload["student_id"])
        if learner is None:
            continue
        entry = {
            "id": event.event_id,
            "student_name": learner["name"],
            **payload,
            "created_at": event.created_at,
        }
        if payload.get("scope") == "world":
            previous, target = payload["from_world"], payload["to_world"]
            stations = WORLDS[previous].stations
            entry.update(
                from_world_title=titles[previous],
                to_world_title=titles[target],
                completed_stations=sum(
                    lesson["completed"] and lesson["id"] in stations for lesson in learner["lessons"]
                ),
                total_stations=len(stations),
                assessment_skills=learner.get("assessment_skills", []),
                beyond_bounds=False,
            )
        else:
            entry["beyond_bounds"] = not bounds["minimum"] <= payload["to_level"] <= bounds["maximum"]
        pending.append(entry)
    return {
        "bounds": bounds,
        "pending": pending,
        "assignments": [
            {"id": event.event_id, **event.payload}
            for event in events
            if event.kind == "lesson-assigned"
        ],
        "audit": [
            {
                "id": event.event_id,
                "kind": event.kind,
                "at": event.created_at,
                "actor_name": actors.get(event.actor_membership_id),
                "details": {
                    **event.payload,
                    **({
                        "title": f"{titles[event.payload['from_world']]} ← {titles[event.payload['to_world']]}",
                    } if event.payload.get("scope") == "world" else {}),
                },
                "student_name": names.get(
                    event.payload.get("student_id")
                    or requests.get(event.payload.get("approval_id"), {}).get(
                        "student_id"
                    )
                ),
            }
            for event in events[:100]
        ],
    }


@router.get("/dashboard")
def dashboard(
    school_slug: SchoolSlug,
    classroom_id: UUID,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        teacher = teacher_of(db, school_slug, token, classroom_id)
        catalog = lessons(request.app.state.settings)
        report = performance(db, teacher, catalog)
        attach_assessment_estimates(db, teacher, report["students"])
        controls = None
        if controls_available(db):
            actors = {
                member: name
                for member, name in db.execute(
                    select(ClassroomMembership.id, Account.display_name)
                    .join(Account, Account.id == ClassroomMembership.account_id)
                    .where(
                        *classroom_scope(ClassroomMembership, teacher),
                        ClassroomMembership.role == "teacher",
                    )
                )
            }
            controls = control_view(
                teacher_events(db, teacher), report["students"], actors
            )
        return {
            **report,
            "classroom": {
                "id": teacher.classroom.id,
                "name": teacher.classroom.display_name,
            },
            "catalog": [{"id": key, **value} for key, value in catalog.items()],
            "controls": controls,
        }


@router.put("/bounds")
def update_bounds(
    school_slug: SchoolSlug,
    classroom_id: UUID,
    data: Bounds,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        teacher = teacher_of(db, school_slug, token, classroom_id)
        if data.minimum > data.maximum:
            raise AccessError(
                422, "BOUNDS_NOT_ORDERED", "Minimum cannot exceed the maximum."
            )
        before = current_bounds(teacher_events(db, teacher, lock=True))
        after = data.model_dump()
        if before != after:
            add_event(db, teacher, "bounds-set", {"before": before, "after": after})
        return after


@router.post("/assignments", status_code=201)
def assign_lesson(
    school_slug: SchoolSlug,
    classroom_id: UUID,
    data: Assignment,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        teacher = teacher_of(db, school_slug, token, classroom_id)
        lesson = lessons(request.app.state.settings).get(data.lesson_id)
        if not lesson:
            raise AccessError(
                422, "UNKNOWN_ACTIVITY", "Only available curriculum can be assigned."
            )
        events = teacher_events(db, teacher, lock=True)
        if any(
            e.kind == "lesson-assigned" and e.payload["lesson_id"] == data.lesson_id
            for e in events
        ):
            raise AccessError(
                409, "ALREADY_ASSIGNED", "This lesson is already assigned."
            )
        payload = {**data.model_dump(mode="json"), "title": lesson["title"]}
        add_event(db, teacher, "lesson-assigned", payload)
        return payload


@router.post("/approvals/{approval_id}/decision")
def decide(
    school_slug: SchoolSlug,
    classroom_id: UUID,
    approval_id: UUID,
    data: Decision,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        teacher = teacher_of(db, school_slug, token, classroom_id)
        events = teacher_events(db, teacher, lock=True)
        approval = next(
            (
                event
                for event in events
                if event.kind == "approval-requested" and event.event_id == approval_id
            ),
            None,
        )
        if approval is None:
            raise AccessError(
                404, "APPROVAL_NOT_FOUND", "Approval request unavailable."
            )
        kind = f"approval-{data.decision}"
        payload = {"approval_id": str(approval_id), "note": data.note.strip()}
        world_request = approval.payload.get("scope") == "world"
        if world_request:
            payload.update({
                key: approval.payload[key] for key in ("scope", "student_id", "from_world", "to_world")
            })
        for event in events:
            if event.event_id == data.decision_id:
                if (
                    event.kind == kind
                    and event.payload == payload
                    and event.actor_membership_id == teacher.membership.id
                ):
                    return {"status": data.decision}
                raise AccessError(
                    409, "EVENT_CONFLICT", "Decision identifier already used."
                )
            if event.kind in {
                "approval-approved",
                "approval-rejected",
            } and event.payload.get("approval_id") == str(approval_id):
                raise AccessError(
                    409, "ALREADY_DECIDED", "This request already has a decision."
                )
        is_active = db.scalar(
            select(ClassroomMembership.id)
            .join(Account, Account.id == ClassroomMembership.account_id)
            .where(
                *classroom_scope(ClassroomMembership, teacher),
                ClassroomMembership.id == UUID(approval.payload["student_id"]),
                ClassroomMembership.role == "student",
                ClassroomMembership.ended_at.is_(None),
                Account.disabled_at.is_(None),
            )
        )
        if not is_active:
            raise AccessError(
                404, "APPROVAL_NOT_FOUND", "Approval request unavailable."
            )
        if data.decision == "approved":
            if world_request:
                previous, target = payload["from_world"], payload["to_world"]
                completed = set(db.scalars(select(LessonProgress.lesson).where(
                    *classroom_scope(LessonProgress, teacher),
                    LessonProgress.membership_id == is_active,
                    LessonProgress.completed.is_(True),
                )))
                if NEXT_WORLD.get(previous) != target or not completed.issuperset(WORLDS[previous].stations):
                    raise AccessError(409, "WORLD_PREREQUISITES_REQUIRED", "Complete the previous world first.")
            else:
                bounds = current_bounds(events)
                if not bounds["minimum"] <= approval.payload["to_level"] <= bounds["maximum"]:
                    raise AccessError(409, "BEYOND_BOUNDS", "The requested level is outside the classroom limits.")
        add_event(db, teacher, kind, payload, event_id=data.decision_id)
        return {"status": data.decision}
