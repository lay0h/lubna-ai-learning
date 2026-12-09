"""Versioned T03 sources eligible for the integrated adaptive journey."""

from dataclasses import dataclass

from app.services.adaptive_learning import LearningEvidence
from app.services.micro_challenges import CONTENT, fingerprint


@dataclass(frozen=True)
class LessonAssessment:
    version: str
    objectives: dict[str, str]
    formative_only: bool = False


LESSONS = {
    "ai-around-me": LessonAssessment("1.1.0-draft.da01.visual.1", {"DA-01": "DA-01"}),
    "human-vs-ai": LessonAssessment(
        "1.1.0-draft.da02.visual.1", {"DA-02": "t13-human-responsibility"}
    ),
    "responsible-ai": LessonAssessment(
        "1.1.0-draft.da03.visual.1", {"DA-03": "t13-responsible-use"}
    ),
    "how-ai-sees": LessonAssessment("1.1.0", {"VI-02": "VI-02"}),
    "vi-train-model": LessonAssessment("1.2.0", {
        "t13-label-quality": "t13-label-quality", "t13-prediction-errors": "t13-prediction-errors",
    }),
    "why-ai-makes-mistakes": LessonAssessment("1.2.0", {"t13-class-balance": "t13-class-balance"}),
    "vi-vision-mission": LessonAssessment("1.2.0", {
        "VI-02": "VI-02", "t13-label-quality": "t13-label-quality",
        "t13-prediction-errors": "t13-prediction-errors", "t13-class-balance": "t13-class-balance",
    }),
    "context": LessonAssessment("1.0.0-draft.ll03.context.1", {
        "meaning": "t13-word-context", "clue": "t13-word-context",
    }),
    "prediction": LessonAssessment("1.1.0-draft.ll04.reply.1", {
        "next_word": "t13-word-prediction", "context": "t13-word-prediction",
    }),
    **{
        f"t11v2-{station}": LessonAssessment(
            "t11-v2-proposal.1", {"AD-V2-CLAIM-JUDGMENT": "t13-claim-status"}
        )
        for station in ("science", "visual", "numbers")
    },
    "different-prompts": LessonAssessment(
        "t12-v2-proposal.1", {"PL-V2-COMPARE": "t13-prompt-improvement"}, formative_only=True
    ),
    "add-context": LessonAssessment(
        "t12-v2-proposal.1", {"PL-V2-CONTEXT": "t13-prompt-context"}, formative_only=True
    ),
    "create-prompt": LessonAssessment(
        "t12-v2-proposal.1", {"PL-V2-BUILD": "t13-prompt-context"}, formative_only=True
    ),
}

MAPPED_SKILLS = {skill for lesson in LESSONS.values() for skill in lesson.objectives.values()}

VISION_REUSED_CASES = {
    "vi-train-model": {"football-label", "new-shoes"},
    "why-ai-makes-mistakes": {"03-shoes", "05-trees"},
    "vi-vision-mission": {"rgb-yellow", "blur-label", "bikes-errors", "06-cups"},
}


def shared_fingerprint(skill_id, challenge_id):
    """Keep an authored case's identity across its station and T15 versions."""
    lesson, _, item = challenge_id.partition(":")
    if lesson == "how-ai-sees":
        item = {
            "mix-yellow": "rgb-yellow", "mix-white": "rgb-white", "mix-cyan": "journey-rgb-cyan",
        }.get(item)
    elif item not in VISION_REUSED_CASES.get(lesson, ()):
        return None
    if item and any(case["id"] == item for case in CONTENT[skill_id]):
        return fingerprint(skill_id, {"id": item})
    return None


def mapped_event(event):
    lesson = LESSONS.get(event.lesson_id)
    if (
        lesson is None
        or event.curriculum_version != lesson.version
        or event.correct is None
        or not event.rubric_version
        or not event.attempt_index
        or (skill_id := lesson.objectives.get(event.objective_id)) is None
    ):
        return None
    kind = "formative" if lesson.formative_only else event.evidence_kind
    novelty = shared_fingerprint(skill_id, event.challenge_id)
    return LearningEvidence(
        event_id=event.event_id,
        membership_id=event.membership_id,
        lab_id=event.lab_id,
        activity_id=event.activity_id,
        challenge_id=f"t15:{novelty}" if novelty else event.challenge_id,
        skill_id=skill_id,
        objective_id=event.objective_id,
        rubric_version=event.rubric_version,
        difficulty=event.difficulty or 1,
        attempt_index=event.attempt_index,
        correct=event.correct,
        hints_used=event.hints_used,
        timestamp=event.timestamp,
        evidence_kind=kind,
        support_key=event.subskill_id or event.objective_id,
    )
