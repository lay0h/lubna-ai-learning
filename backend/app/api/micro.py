"""T15 classroom-scoped assignments, hints, objective attempts and reflection."""

import hashlib
import hmac
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field, StrictStr
from sqlalchemy import func, select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.adaptive import T15_SKILLS, completed_context, skill_state, skill_uses_t03
from app.api.learning import principal
from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.services.access_errors import AccessError
from app.services.adaptive_learning import (
    MODEL_VERSION,
    POLICY_VERSION,
    recommend,
)
from app.services.adaptive_support import support_for
from app.services.balance_missions import SKILL_ID as BALANCE_SKILL, select_mission
from app.services.micro_challenges import (
    Blueprint,
    formative_feedback,
    grade,
    provider_for,
    reflection_category,
)
from app.services.micro_evidence import (
    assignment_scope,
    bind_student_assessment,
    classroom_bounds,
    learning_event,
    preferred_theme,
)
from app.services.micro_generation_v2 import MockV2Provider, generate
from app.services.t03_evidence import read_student_evidence
from app.services.t13_journey import LESSONS, mapped_event, shared_fingerprint
from app.services.world_progression import require_world_access

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/micro", tags=["T15 micro-challenges"]
)
Option = Annotated[StrictStr, Field(min_length=1, max_length=8)]


class Serve(BaseModel):
    model_config = ConfigDict(extra="forbid")
    after: UUID | None = None
    practice: bool = False
    interest: Literal["gaming", "football"] | None = None
    lesson_id: Annotated[str, Field(min_length=1, max_length=64)] | None = None


class EventRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    event: UUID


class AttemptRequest(EventRequest):
    answers: Annotated[
        dict[Option, Option | Annotated[list[Option], Field(max_length=3)]],
        Field(min_length=1, max_length=3),
    ]


class ReflectionRequest(EventRequest):
    text: Annotated[StrictStr, Field(min_length=1, max_length=220)]


def not_found():
    return AccessError(404, "CHALLENGE_NOT_FOUND", "This challenge is unavailable.")


def lock(db, member):
    # A transaction-scoped advisory lock serializes mutations for one membership
    # without granting T15 write access to the membership table.
    lock_key = int.from_bytes(hashlib.sha256(member.id.bytes).digest()[:8], signed=True)
    db.execute(select(func.pg_advisory_xact_lock(lock_key)))


def latest(db, member, skill_id):
    return db.scalar(
        select(MicroAssignment)
        .where(
            *assignment_scope(member),
            MicroAssignment.skill_id == skill_id,
        )
        .order_by(MicroAssignment.created_at.desc(), MicroAssignment.id.desc())
        .limit(1)
    )


def events_for(db, assignment):
    return db.scalars(
        select(MicroEvent)
        .where(
            MicroEvent.school_id == assignment.school_id,
            MicroEvent.membership_id == assignment.membership_id,
            MicroEvent.assignment_id == assignment.id,
        )
        .order_by(MicroEvent.created_at, MicroEvent.event_id)
    ).all()


def view(db, assignment):
    events = events_for(db, assignment)
    attempts = [event.outcome for event in events if event.kind == "attempt"]
    public = {
        key: val for key, val in assignment.content.items() if key != "fingerprint"
    }
    return {
        "schema_version": 1,
        "id": str(assignment.id),
        "challenge": public,
        "source": assignment.provenance["source"],
        "fallback": assignment.provenance["validation"].endswith("fallback"),
        "instruction": assignment.provenance["instruction"],
        "hint": next(
            (event.outcome["hint"] for event in events if event.kind == "hint"), None
        ),
        "last_attempt": attempts[-1] if attempts else None,
        "reflection_feedback": next(
            (
                event.outcome["feedback"]
                for event in events
                if event.kind == "reflection"
            ),
            None,
        ),
    }


def profile(db, student, skill_id, settings, interest=None, *, pending=(), snapshot=None):
    state = skill_state(db, student, T15_SKILLS[skill_id], pending=pending, snapshot=snapshot)
    bounds = classroom_bounds(db, student.membership, settings, available=True)
    return state, recommend(state, bounds, interest=interest)


def lesson_exposure(snapshot, skill_id):
    if snapshot is None:
        return set()
    return {
        digest for challenge in snapshot.exposed_challenge_ids
        if (digest := shared_fingerprint(skill_id, challenge)) is not None
    }


@router.post("/skills/{skill_id}/next")
def serve(
    skill_id: str,
    data: Serve,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    settings = request.app.state.settings
    with db.begin():
        student = principal(db, school_slug, token)
        bind_student_assessment(db, student)
        member = student.membership
        skill = T15_SKILLS.get(skill_id)
        if skill is None:
            raise AccessError(
                404, "SKILL_NOT_AVAILABLE", "This adaptive skill is unavailable."
            )
        require_world_access(db, student, skill["labId"])
        snapshot = None
        if data.lesson_id is not None:
            lesson = LESSONS.get(data.lesson_id)
            if (
                lesson is None
                or skill_id not in lesson.objectives.values()
                or not completed_context(db, student, data.lesson_id, settings)
            ):
                raise AccessError(404, "ADAPTIVE_CONTEXT_UNAVAILABLE", "Finish the lesson first.")
            snapshot = read_student_evidence(db, student)
            if not any(
                event.lesson_id == data.lesson_id
                and (mapped := mapped_event(event)) is not None
                and mapped.skill_id == skill_id
                for event in snapshot.events
            ):
                raise AccessError(404, "ADAPTIVE_CONTEXT_UNAVAILABLE", "This lesson has no eligible activity.")
        lock(db, member)
        current = latest(db, member, skill_id)
        if current is not None:
            if data.after is None or current.previous_id == data.after:
                return view(db, current)
            if current.id != data.after or not any(
                event.kind == "attempt" for event in events_for(db, current)
            ):
                raise AccessError(
                    409, "CHALLENGE_CHANGED", "Resume the current challenge."
                )
        elif data.after is not None:
            raise not_found()

        interest = preferred_theme(db, student, data.interest)
        if snapshot is None and skill_uses_t03(skill):
            snapshot = read_student_evidence(db, student)
        state, instruction = profile(db, student, skill_id, settings, interest, snapshot=snapshot)
        guided = instruction.action in {"alternative_explanation", "guided_practice"}
        role = (
            "guided"
            if guided or (current is None and data.practice)
            else ("independent" if current is None else "followup")
        )
        seen = set(
            db.scalars(
                select(MicroAssignment.fingerprint).where(
                    *assignment_scope(member),
                    MicroAssignment.skill_id == skill_id,
                )
            )
        )
        seen.update(lesson_exposure(snapshot, skill_id))
        theme = interest or (
            current.content["theme"] if current is not None else None
        )
        blueprint = Blueprint(skill_id, skill["labId"], role, instruction.difficulty)
        version = settings.t15_generation_version
        provider = (
            MockV2Provider()
            if version == "v2" and settings.t15_provider == "mock"
            else provider_for(settings)
        )
        selected = (
            select_mission(blueprint.difficulty, seen, role)
            if data.lesson_id is not None and skill_id == BALANCE_SKILL else None
        )
        if selected is None:
            selected = generate(
                blueprint,
                seen,
                provider,
                version=version,
                action=instruction.action,
                theme=theme,
                missing_key=settings.t15_provider == "hosted" and not settings.t15_api_key,
            )
        if selected is None:
            return {"schema_version": 1, "status": "no_fresh_assessment"}
        content, scoring, provenance = selected
        reason = asdict(instruction)
        if role == "guided" and not guided:
            reason.update(
                action="guided_practice",
                reason="optional_learning_practice",
                message_ar="خلّنا نتدرّب مع لُبنى قبل ما تجرّب بنفسك.",
            )
        explanation = support_for(state) if guided else None
        if guided and current is not None and explanation is None:
            explanation = current.scoring["explanation"]
        provenance["instruction"] = {
            "action": reason["action"],
            "reason": reason["reason"],
            "message_ar": reason["message_ar"],
            "explanation": explanation,
            "mastery_probability": state.mastery,
            "policy_version": POLICY_VERSION,
            "parameter_version": MODEL_VERSION,
        }
        assignment = MicroAssignment(
            id=uuid4(),
            school_id=member.school_id,
            classroom_id=member.classroom_id,
            membership_id=member.id,
            skill_id=skill_id,
            fingerprint=content["fingerprint"],
            previous_id=current.id if current else None,
            content=content,
            scoring=scoring,
            provenance=provenance,
            created_at=datetime.now(UTC),
        )
        db.add(assignment)
        db.flush()
        return view(db, assignment)


@router.get("/skills/{skill_id}/current")
def current_challenge(
    skill_id: str, school_slug: SchoolSlug, token: SessionToken, db: Database
):
    with db.begin():
        student = principal(db, school_slug, token)
        bind_student_assessment(db, student)
        if skill_id not in T15_SKILLS:
            raise not_found()
        require_world_access(db, student, T15_SKILLS[skill_id]["labId"])
        assignment = latest(db, student.membership, skill_id)
        if assignment is None:
            raise not_found()
        return view(db, assignment)


def begin_event(db, student, challenge_id, event_id, kind, payload):
    member = student.membership
    lock(db, member)
    assignment = db.scalar(
        select(MicroAssignment).where(
            *assignment_scope(member),
            MicroAssignment.id == challenge_id,
        )
    )
    if assignment is None or assignment.skill_id not in T15_SKILLS:
        raise not_found()
    require_world_access(db, student, T15_SKILLS[assignment.skill_id]["labId"])
    event = db.get(MicroEvent, (member.school_id, member.id, event_id))
    if event is not None:
        if (
            event.assignment_id != challenge_id
            or event.kind != kind
            or event.request != payload
        ):
            raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
        return assignment, event.outcome
    if latest(db, member, assignment.skill_id).id != challenge_id:
        raise AccessError(409, "CHALLENGE_CHANGED", "Resume the current challenge.")
    return assignment, None


def persist(db, assignment, event_id, kind, payload, outcome):
    row = MicroEvent(
        school_id=assignment.school_id,
        membership_id=assignment.membership_id,
        assignment_id=assignment.id,
        event_id=event_id,
        kind=kind,
        request=payload,
        outcome=outcome,
        created_at=datetime.now(UTC),
    )
    db.add(row)
    db.flush()
    return row


@router.post("/assignments/{challenge_id}/attempts")
def attempt(
    challenge_id: UUID,
    data: AttemptRequest,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        student = principal(db, school_slug, token)
        bind_student_assessment(db, student)
        answers = {
            key: sorted(value) if isinstance(value, list) else value
            for key, value in data.answers.items()
        }
        assignment, replay = begin_event(
            db, student, challenge_id, data.event, "attempt", answers
        )
        if replay is not None:
            return replay
        try:
            normalized, score, maximum = grade(assignment.content, assignment.scoring, answers)
        except ValueError as exc:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", str(exc)) from None
        events = events_for(db, assignment)
        index = 1 + sum(event.kind == "attempt" for event in events)
        hints = sum(event.kind == "hint" for event in events)
        correct = score == maximum
        mode = assignment.content["mode"]
        skill = T15_SKILLS[assignment.skill_id]
        snapshot = read_student_evidence(db, student) if skill_uses_t03(skill) else None
        exposed = assignment.fingerprint in lesson_exposure(snapshot, assignment.skill_id)
        if mode == "guided":
            kind = "guided"
        elif index == 1 and hints == 0 and score in {0, maximum} and not exposed:
            kind = "independent"
        else:
            kind = "formative"
        accepted = {
            "schema_version": 1,
            "score": score,
            "maximum": maximum,
            "correct": correct,
            "attempt_index": index,
            "hints_used": hints,
            "evidence_kind": kind,
            "feedback": assignment.scoring["explanation"],
            "rubric_version": assignment.content["rubric_version"],
        }
        if not correct:
            key = assignment.scoring["answer"]
            part = next(part for part in normalized if normalized[part] != key[part])
            cues = assignment.scoring.get("support_keys", {}).get(part, {})
            selected = normalized[part]
            accepted["support_key"] = cues.get(selected, part) if isinstance(selected, str) else part
        row = MicroEvent(
            school_id=assignment.school_id,
            membership_id=assignment.membership_id,
            assignment_id=assignment.id,
            event_id=data.event,
            kind="attempt",
            request=answers,
            outcome=accepted,
            created_at=datetime.now(UTC),
        )
        state, suggested = profile(
            db,
            student,
            assignment.skill_id,
            request.app.state.settings,
            assignment.content["theme"],
            pending=(learning_event(assignment, row),),
            snapshot=snapshot,
        )
        result = {
            **accepted,
            "mastery_probability": state.mastery,
            "independent_observations": state.independent_count,
            "recommendation": asdict(suggested),
        }
        # JSONB round trips tuples as lists. Normalize the immediate response as well.
        result["recommendation"]["excluded_challenge_ids"] = list(
            suggested.excluded_challenge_ids
        )
        row.outcome = result
        db.add(row)
        return result


@router.post("/assignments/{challenge_id}/hints")
def hint(
    challenge_id: UUID,
    data: EventRequest,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
):
    with db.begin():
        student = principal(db, school_slug, token)
        bind_student_assessment(db, student)
        assignment, replay = begin_event(
            db, student, challenge_id, data.event, "hint", {}
        )
        if replay is not None:
            return replay
        if assignment.content["mode"] != "guided":
            raise AccessError(
                409, "INDEPENDENT_NO_HINT", "This mission is an independent check."
            )
        existing = next(
            (event for event in events_for(db, assignment) if event.kind == "hint"),
            None,
        )
        if existing is not None:
            raise AccessError(
                409, "NO_MORE_HINTS", "The available hint was already shown."
            )
        outcome = {"hint": assignment.scoring["hint"]}
        persist(db, assignment, data.event, "hint", {}, outcome)
        return outcome


@router.post("/assignments/{challenge_id}/reflection")
def reflection(
    challenge_id: UUID,
    data: ReflectionRequest,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
):
    with db.begin():
        student = principal(db, school_slug, token)
        bind_student_assessment(db, student)
        member = student.membership
        # The digest is for replay detection only. Neither the text nor the digest
        # is sent to the LLM, and this event never enters the evidence projection.
        digest = hmac.new(
            request.app.state.settings.access_key(),
            b"t15-reflection:" + member.id.bytes + data.text.encode(),
            "sha256",
        ).hexdigest()
        payload = {"digest": digest}
        assignment, replay = begin_event(
            db, student, challenge_id, data.event, "reflection", payload
        )
        if replay is not None:
            return replay
        prior = events_for(db, assignment)
        if not any(event.kind == "attempt" for event in prior):
            raise AccessError(
                409, "ATTEMPT_REQUIRED", "Try the mission before reflecting."
            )
        if any(event.kind == "reflection" for event in prior):
            raise AccessError(
                409, "REFLECTION_ALREADY_SAVED", "Your reflection was already saved."
            )
        category = reflection_category(data.text)
        outcome = {
            "feedback": formative_feedback(
                category, provider_for(request.app.state.settings)
            ),
            "evidence_kind": "formative",
            "mastery_eligible": False,
        }
        persist(db, assignment, data.event, "reflection", payload, outcome)
        return outcome
