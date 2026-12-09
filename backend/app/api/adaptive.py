"""Student-scoped read model over the persisted T03 evidence ledger."""

import json
from dataclasses import asdict
from itertools import chain
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from sqlalchemy import select

from app.api.access import Database, SchoolSlug, SessionToken
from app.api import vision_stations
from app.api.learning import lesson_world, principal, release, scoped
from app.database.learning import LessonProgress
from app.database.micro_challenges import MicroAssignment
from app.services.access_errors import AccessError
from app.services.adaptive_learning import (
    MODEL_VERSION,
    POLICY_VERSION,
    LearningEvidence,
    estimate,
    recommend,
)
from app.services.micro_challenges import CONTENT
from app.services.micro_evidence import (
    assignment_scope,
    bind_student_assessment,
    classroom_bounds,
    preferred_theme,
    trusted_events,
)
from app.services.t03_evidence import read_student_evidence
from app.services.t03_recommendations import RecommendationResult
from app.services.t13_journey import LESSONS, MAPPED_SKILLS, mapped_event
from app.services.world_progression import require_world_access

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/adaptive", tags=["T13 adaptive"]
)
CATALOG = json.loads(
    (
        Path(__file__).resolve().parents[3]
        / "curriculum/learning-outcomes/t13-skills-v1.json"
    ).read_text(encoding="utf-8")
)
ACTIVE_SKILLS = {skill["id"]: skill for skill in CATALOG["skills"] if "t03" in skill}
T15_SKILLS = {
    skill["id"]: skill for skill in CATALOG["skills"] if skill["id"] in CONTENT
}
assert CONTENT.keys() == T15_SKILLS.keys()


def skill_uses_t03(skill):
    return "t03" in skill or skill["id"] in MAPPED_SKILLS


def skill_state(db, student, skill, *, available=True, pending=(), snapshot=None):
    member = student.membership
    membership_id = str(member.id)
    t15_events = (
        trusted_events(db, member, skill["id"]) if available and skill["id"] in T15_SKILLS else ()
    )
    if snapshot is None and skill_uses_t03(skill):
        snapshot = read_student_evidence(db, student)
    served = db.execute(select(MicroAssignment.fingerprint, MicroAssignment.created_at).where(
        *assignment_scope(member), MicroAssignment.skill_id == skill["id"],
    )) if available and snapshot is not None else ()
    return estimate_skill(membership_id, skill, snapshot, chain(t15_events, pending), served=served)


def estimate_skill(membership_id, skill, snapshot, assessments, *, served=()):
    exposure = {f"t15:{fingerprint}": time for fingerprint, time in served}
    lesson_events = (
        event for event in _t03_events(snapshot, skill)
        if event.challenge_id not in exposure or event.timestamp < exposure[event.challenge_id]
    )
    return estimate(
        membership_id, skill["id"], chain(lesson_events, assessments)
    )


def _t03_events(snapshot, skill):
    mapping = skill.get("t03")
    if snapshot is None:
        return

    for event in snapshot.events:
        mapped = mapped_event(event)
        if mapped is not None and mapped.skill_id == skill["id"]:
            yield mapped
            continue
        if (
            mapping
            and event.skill_id == skill["id"]
            and event.lesson_id == mapping["lesson"]
            and event.activity_id == mapping["activity"]
            and event.curriculum_version == CATALOG["referenceRelease"]
        ):
            payload = event.t13_v1()
            if payload is not None:
                yield LearningEvidence(**payload)


def completed_context(db, student, lesson_id, settings):
    lesson = LESSONS.get(lesson_id)
    if lesson is None:
        return None
    require_world_access(db, student, lesson_world(lesson_id))
    if lesson.version == vision_stations.VERSION and not vision_stations.enabled(settings, lesson_id):
        return None
    return db.scalar(select(LessonProgress.id).where(
        *scoped(student),
        LessonProgress.lesson == lesson_id,
        LessonProgress.completed.is_(True),
    ))


@router.get("/lessons/{lesson_id}")
def lesson_recommendation(
    lesson_id: str, school_slug: SchoolSlug, token: SessionToken, db: Database, request: Request
):
    with db.begin():
        student = principal(db, school_slug, token)
        if not bind_student_assessment(db, student, required=False):
            return {"recommendation": None}
        settings = request.app.state.settings
        if not completed_context(db, student, lesson_id, settings):
            return {"recommendation": None}
        snapshot = read_student_evidence(db, student)
        recent = sorted(
            (event for event in snapshot.events if event.lesson_id == lesson_id),
            key=lambda event: (event.timestamp, event.event_id),
            reverse=True,
        )
        graded = [item for event in recent if (item := mapped_event(event)) is not None]
        if not graded:
            return {"recommendation": None}

        # Prefer a concept that caused difficulty in this station, then let the
        # full evidence history decide what support the learner still needs.
        focus = next((event for event in graded if not event.correct), graded[0])
        skill = T15_SKILLS[focus.skill_id]
        state = skill_state(db, student, skill, snapshot=snapshot)
        bounds = classroom_bounds(db, student.membership, settings, available=True)
        advice = recommend(state, bounds)
        return {"recommendation": {
            "skill_id": focus.skill_id,
            "action": advice.action,
            "message_ar": advice.message_ar,
        }}


@router.get("/skills/{skill_id}", response_model=RecommendationResult)
def adaptive_skill(
    skill_id: str,
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    request: Request,
    interest: Literal["gaming", "football"] | None = None,
):
    with db.begin():
        student = principal(db, school_slug, token)
        available = bind_student_assessment(db, student, required=False)
        skill = ACTIVE_SKILLS.get(skill_id) or T15_SKILLS.get(skill_id)
        if skill is None:
            raise AccessError(
                404, "SKILL_NOT_AVAILABLE", "This adaptive skill is unavailable."
            )
        require_world_access(db, student, skill["labId"])
        member = student.membership
        state = skill_state(db, student, skill, available=available)
        settings = request.app.state.settings
        bounds = classroom_bounds(db, member, settings, available)
        recommendation = recommend(state, bounds, interest=preferred_theme(db, student, interest))
        mapping = skill.get("t03")
        next_item_id = None
        if (
            mapping
            and recommendation.action == "independent_check"
            and mapping["kind"] == "independent"
            and mapping["difficulty"] == recommendation.difficulty
            and not (settings.discovery_student_flow and mapping["lesson"] == "ai-around-me")
        ):
            lesson_key = mapping["lesson"]
            items = release(CATALOG["referenceRelease"])["lessons"][lesson_key]["items"]
            seen = set(recommendation.excluded_challenge_ids)
            next_item_id = next(
                (
                    item["id"]
                    for item in items
                    if f"{lesson_key}:{item['id']}" not in seen
                ),
                None,
            )
        return RecommendationResult(
            schema_version=1,
            skill_id=skill_id,
            mastery_probability=state.mastery,
            independent_observations=state.independent_count,
            parameter_version=MODEL_VERSION,
            policy_version=POLICY_VERSION,
            recommendation=asdict(recommendation),
            next_item_id=next_item_id,
        )
