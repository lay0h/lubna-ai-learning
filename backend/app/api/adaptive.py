"""Student-scoped read model over the persisted T03 evidence ledger."""

import json
from itertools import chain
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal, release
from app.services.access_errors import AccessError
from app.services.adaptive_learning import (
    MODEL_VERSION,
    POLICY_VERSION,
    DifficultyBounds,
    LearningEvidence,
    Recommendation,
    estimate,
    recommend,
)
from app.services.micro_challenges import CONTENT
from app.services.micro_evidence import trusted_events
from app.services.t03_evidence import read_student_evidence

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


def skill_state(db, student, skill):
    member = student.membership
    membership_id = str(member.id)
    t15_events = (
        trusted_events(db, member, skill["id"]) if skill["id"] in T15_SKILLS else ()
    )
    return estimate(
        membership_id, skill["id"], chain(_t03_events(db, student, skill), t15_events)
    )


class AdaptiveResult(BaseModel):
    schema_version: Literal[1] = 1
    skill_id: str
    mastery_probability: float = Field(ge=0, le=1)
    independent_observations: int = Field(ge=0)
    parameter_version: Literal["bkt-provisional-v1"] = MODEL_VERSION
    policy_version: Literal["t13-policy-v1"] = POLICY_VERSION
    recommendation: Recommendation
    next_item_id: str | None = None


def _t03_events(db, student, skill):
    mapping = skill.get("t03")
    if mapping is None:
        return

    # Only the published reference activities are approved producers for T13 v1.
    snapshot = read_student_evidence(db, student)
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


@router.get("/skills/{skill_id}", response_model=AdaptiveResult)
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
        skill = ACTIVE_SKILLS.get(skill_id) or T15_SKILLS.get(skill_id)
        if skill is None:
            raise AccessError(
                404, "SKILL_NOT_AVAILABLE", "This adaptive skill is unavailable."
            )
        member = student.membership
        state = skill_state(db, student, skill)
        bounds = request.app.state.settings.adaptive_classroom_bounds.get(
            member.classroom_id, DifficultyBounds()
        )
        recommendation = recommend(state, bounds, interest=interest)
        mapping = skill.get("t03")
        next_item_id = None
        if (
            mapping
            and recommendation.action == "independent_check"
            and mapping["kind"] == "independent"
            and mapping["difficulty"] == recommendation.difficulty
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
        return AdaptiveResult(
            skill_id=skill_id,
            mastery_probability=state.mastery,
            independent_observations=state.independent_count,
            recommendation=recommendation,
            next_item_id=next_item_id,
        )
