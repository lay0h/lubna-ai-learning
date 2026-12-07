"""Student-scoped read model over the persisted T03 evidence ledger."""

import json
from collections import Counter
from itertools import chain
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field
from sqlalchemy import and_, literal, null, select, union_all

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal, release, scoped
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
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
    mapping = skill.get("t03")
    t03_events = (
        _adapt_t03(
            _scoped_evidence(db, student, mapping["lesson"]), membership_id, skill
        )
        if mapping
        else ()
    )
    t15_events = (
        trusted_events(db, member, skill["id"]) if skill["id"] in T15_SKILLS else ()
    )
    return estimate(membership_id, skill["id"], chain(t03_events, t15_events))


class AdaptiveResult(BaseModel):
    schema_version: Literal[1] = 1
    skill_id: str
    mastery_probability: float = Field(ge=0, le=1)
    independent_observations: int = Field(ge=0)
    parameter_version: Literal["bkt-provisional-v1"] = MODEL_VERSION
    policy_version: Literal["t13-policy-v1"] = POLICY_VERSION
    recommendation: Recommendation
    next_item_id: str | None = None


def _scoped_evidence(db, student, lesson_key):
    def read(model, *, is_hint):
        return (
            select(
                LessonProgress.id.label("progress_id"),
                LessonProgress.release,
                model.event_id,
                model.item,
                model.created_at,
                literal(is_hint).label("is_hint"),
                (null() if is_hint else model.correct).label("correct"),
            )
            .join(
                LessonProgress,
                and_(
                    LessonProgress.id == model.progress_id,
                    LessonProgress.school_id == model.school_id,
                ),
            )
            .where(*scoped(student), LessonProgress.lesson == lesson_key)
        )

    events = union_all(
        read(ActivityAttempt, is_hint=False), read(ActivityHint, is_hint=True)
    )
    # One statement gives the hints and attempts one database snapshot. At a
    # timestamp tie, a hint is treated conservatively as preceding the attempt.
    return db.execute(events).all()


def _adapt_t03(rows, membership_id, skill):
    attempts: Counter = Counter()
    hints: Counter = Counter()
    mapping = skill["t03"]
    for row in sorted(rows, key=lambda r: (r.created_at, not r.is_hint, r.event_id)):
        if row.release != CATALOG["referenceRelease"]:
            continue
        lesson = release(row.release)["lessons"][mapping["lesson"]]
        if (
            lesson["objectiveId"] != skill["id"]
            or lesson["activity"] != mapping["activity"]
        ):
            continue
        key = (row.progress_id, row.item)
        if row.is_hint:
            hints[key] += 1
            continue
        attempts[key] += 1
        yield LearningEvidence(
            event_id=f"t03:{row.progress_id}:{row.event_id}",
            membership_id=membership_id,
            lab_id=skill["labId"],
            activity_id=lesson["activity"],
            challenge_id=f"{mapping['lesson']}:{row.item}",
            skill_id=skill["id"],
            objective_id=lesson["objectiveId"],
            rubric_version=lesson.get(
                "rubric", f"t03:{row.release}:{mapping['lesson']}"
            ),
            difficulty=mapping["difficulty"],
            attempt_index=attempts[key],
            correct=row.correct,
            hints_used=hints[key],
            timestamp=row.created_at,
            evidence_kind=mapping["kind"]
            if attempts[key] == 1 and not hints[key]
            else "formative",
        )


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
