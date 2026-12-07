"""Allow trusted T13 providers to return an advisory recommendation to T03."""

from collections.abc import Callable, Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy.orm import Session

from app.services.access import Principal
from app.services.t03_evidence import LearningEvent, read_student_evidence
from app.services.t03_skill_catalog import ACTIVITIES

Difficulty = Literal[1, 2, 3]


class RecommendationInput(BaseModel):
    schema_version: Literal[1] = 1
    membership_id: str
    skill_id: str
    minimum_difficulty: Difficulty
    maximum_difficulty: Difficulty
    events: tuple[LearningEvent, ...]
    excluded_challenge_ids: tuple[str, ...]


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal[
        "alternative_explanation",
        "guided_practice",
        "independent_check",
        "harder_challenge",
    ]
    reason: str
    difficulty: Difficulty
    message_ar: str
    example_theme: str | None = None
    excluded_challenge_ids: tuple[str, ...] = ()
    approval_required_for_major_unlock: Literal[True]
    curriculum_unlock_granted: Literal[False]


class RecommendationResult(BaseModel):
    """The T13 v1 response shape, with explicit progression safeguards."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    skill_id: str
    mastery_probability: float = Field(ge=0, le=1)
    independent_observations: int = Field(ge=0)
    parameter_version: str
    policy_version: str
    recommendation: Recommendation
    next_item_id: str | None = None


RecommendationProvider = Callable[
    [RecommendationInput], RecommendationResult | dict | None
]


def recommendation_for_student(
    db: Session,
    student: Principal,
    *,
    skill_id: str,
    minimum: Difficulty,
    maximum: Difficulty,
    provider: RecommendationProvider | None = None,
    allowed_items: Mapping[str, str] | None = None,
) -> RecommendationResult | None:
    """Call a trusted provider with teacher bounds from server configuration.

    allowed_items maps item IDs to challenge IDs validated by the calling T03
    route for the active lesson. Without that validation no target is offered.
    """
    if provider is None:
        return None
    if not 1 <= minimum <= maximum <= 3:
        raise ValueError("Invalid teacher difficulty bounds.")
    lessons = {
        mapping.lesson_id
        for mapping in ACTIVITIES
        if any(
            mapping.skill_for(objective) == skill_id for objective in mapping.objectives
        )
    }
    if not lessons:
        return None
    snapshot = read_student_evidence(db, student)
    context = RecommendationInput(
        membership_id=snapshot.membership_id,
        skill_id=skill_id,
        minimum_difficulty=minimum,
        maximum_difficulty=maximum,
        events=tuple(event for event in snapshot.events if event.skill_id == skill_id),
        excluded_challenge_ids=tuple(
            challenge
            for challenge in snapshot.exposed_challenge_ids
            if challenge.partition(":")[0] in lessons
        ),
    )
    offered = provider(context)
    if offered is None:
        return None
    try:
        result = RecommendationResult.model_validate(offered)
    except ValidationError:
        return None
    advice = result.recommendation
    if result.skill_id != skill_id or not minimum <= advice.difficulty <= maximum:
        return None
    challenge = (allowed_items or {}).get(result.next_item_id)
    excluded = set(context.excluded_challenge_ids) | set(advice.excluded_challenge_ids)
    if (
        not challenge
        or challenge in excluded
        or challenge.partition(":")[0] not in lessons
    ):
        result = result.model_copy(update={"next_item_id": None})
    return result
