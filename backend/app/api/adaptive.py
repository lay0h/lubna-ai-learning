"""Student-scoped read model over the persisted T03 evidence ledger."""

import json
from dataclasses import asdict
from itertools import chain
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal, release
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
    bind_student_assessment,
    classroom_bounds,
    preferred_theme,
    trusted_events,
)
from app.services.t03_evidence import read_student_evidence
from app.services.t03_recommendations import RecommendationResult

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


def skill_state(db, student, skill, *, available=True, pending=()):
    member = student.membership
    membership_id = str(member.id)
    t15_events = (
        trusted_events(db, member, skill["id"]) if available and skill["id"] in T15_SKILLS else ()
    )
    snapshot = read_student_evidence(db, student) if skill.get("t03") else None
    return estimate_skill(membership_id, skill, snapshot, chain(t15_events, pending))


def estimate_skill(membership_id, skill, snapshot, assessments):
    return estimate(
        membership_id, skill["id"], chain(_t03_events(snapshot, skill), assessments)
    )


def _t03_events(snapshot, skill):
    mapping = skill.get("t03")
    if snapshot is None or mapping is None:
        return

    # Only the published reference activities are approved producers for T13 v1.
    for event in snapshot.events:
        if (
            event.skill_id == skill["id"]
            and event.lesson_id == mapping["lesson"]
            and event.activity_id == mapping["activity"]
            and event.curriculum_version == CATALOG["referenceRelease"]
        ):
            payload = event.t13_v1()
            if payload is not None:
                yield LearningEvidence(**payload)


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
