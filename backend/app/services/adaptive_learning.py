"""T13 inference and instructional policy for server-graded learning evidence."""

from dataclasses import dataclass
from datetime import datetime
from typing import Literal

EvidenceKind = Literal["formative", "guided", "independent", "completion"]
MODEL_VERSION = "bkt-provisional-v1"
POLICY_VERSION = "t13-policy-v1"


@dataclass(frozen=True)
class BKT:
    initial: float = 0.20
    learn: float = 0.15
    guess: float = 0.20
    slip: float = 0.10

    def __post_init__(self):
        if not all(0 <= x <= 1 for x in (self.initial, self.learn)):
            raise ValueError("Initial and transition probabilities must be in [0, 1].")
        if not (
            0 < self.guess < 1 and 0 < self.slip < 1 and self.guess + self.slip < 1
        ):
            raise ValueError("Guess and slip must be interior and distinguish mastery.")

    def update(self, prior: float, correct: bool) -> tuple[float, float]:
        """Return the posterior for this observation and the next opportunity's prior."""
        if not 0 <= prior <= 1 or type(correct) is not bool:
            raise ValueError("A valid probability and binary observation are required.")
        known = (1 - self.slip if correct else self.slip) * prior
        unknown = (self.guess if correct else 1 - self.guess) * (1 - prior)
        posterior = known / (known + unknown)
        return posterior, min(1.0, posterior + (1 - posterior) * self.learn)


@dataclass(frozen=True)
class LearningEvidence:
    event_id: str
    membership_id: str
    lab_id: str
    activity_id: str
    challenge_id: str
    skill_id: str
    objective_id: str
    rubric_version: str
    difficulty: int
    attempt_index: int
    correct: bool | None
    hints_used: int
    timestamp: datetime
    evidence_kind: EvidenceKind
    schema_version: Literal[1] = 1
    support_key: str | None = None

    def __post_init__(self):
        ids = (
            self.event_id,
            self.membership_id,
            self.lab_id,
            self.activity_id,
            self.challenge_id,
            self.skill_id,
            self.objective_id,
            self.rubric_version,
        )
        if any(not isinstance(value, str) or not value.strip() for value in ids):
            raise ValueError("Evidence identifiers are required.")
        if type(self.schema_version) is not int or self.schema_version != 1:
            raise ValueError("Unsupported evidence schema version.")
        if type(self.difficulty) is not int or not 1 <= self.difficulty <= 3:
            raise ValueError("Difficulty must be an integer from one to three.")
        if type(self.attempt_index) is not int or self.attempt_index < 1:
            raise ValueError("Attempt index must be a positive integer.")
        if type(self.hints_used) is not int or self.hints_used < 0:
            raise ValueError("Hint count must be a nonnegative integer.")
        if (
            not isinstance(self.timestamp, datetime)
            or self.timestamp.utcoffset() is None
        ):
            raise ValueError("Evidence requires a timezone-aware server timestamp.")
        if self.evidence_kind == "completion":
            if self.correct is not None:
                raise ValueError("Completion cannot carry an assessment score.")
        elif (
            self.evidence_kind not in ("formative", "guided", "independent")
            or type(self.correct) is not bool
        ):
            raise ValueError("Assessment evidence requires a validated binary score.")


@dataclass(frozen=True)
class SkillState:
    mastery: float
    independent_count: int
    history: tuple[LearningEvidence, ...]
    independent: tuple[LearningEvidence, ...]


def estimate(
    membership_id: str, skill_id: str, events, model: BKT = BKT()
) -> SkillState:
    """Rebuild one skill from immutable evidence, including late arrivals."""
    unique: dict[str, LearningEvidence] = {}
    for event in events:
        if event.membership_id != membership_id or event.skill_id != skill_id:
            raise ValueError("Evidence is outside the requested membership or skill.")
        previous = unique.setdefault(event.event_id, event)
        if previous != event:
            raise ValueError("Conflicting payloads for the same evidence event.")
    history = tuple(sorted(unique.values(), key=lambda e: (e.timestamp, e.event_id)))
    prior = model.initial
    observed_challenges: set[str] = set()
    independent = []
    for event in history:
        if event.evidence_kind == "completion":
            continue
        seen = event.challenge_id in observed_challenges
        observed_challenges.add(event.challenge_id)
        if (
            not seen
            and event.evidence_kind == "independent"
            and event.attempt_index == 1
            and event.hints_used == 0
        ):
            independent.append(event)
            _, prior = model.update(prior, event.correct)
    return SkillState(prior, len(independent), history, tuple(independent))


@dataclass(frozen=True)
class DifficultyBounds:
    minimum: int = 1
    maximum: int = 2

    def __post_init__(self):
        if (
            type(self.minimum) is not int
            or type(self.maximum) is not int
            or not 1 <= self.minimum <= self.maximum <= 3
        ):
            raise ValueError(
                "Difficulty bounds must be ordered integers from one to three."
            )


@dataclass(frozen=True)
class Recommendation:
    action: str
    reason: str
    difficulty: int
    message_ar: str
    example_theme: str | None
    excluded_challenge_ids: tuple[str, ...]
    approval_required_for_major_unlock: bool = True
    curriculum_unlock_granted: bool = False


def recommend(
    state: SkillState,
    bounds: DifficultyBounds = DifficultyBounds(),
    *,
    interest: Literal["gaming", "football"] | None = None,
) -> Recommendation:
    graded = [event for event in state.history if event.evidence_kind != "completion"]
    last_guided_success = max(
        (
            i
            for i, event in enumerate(graded)
            if event.evidence_kind == "guided" and event.correct
        ),
        default=0,
    )
    recent = graded[max(last_guided_success, len(graded) - 3) :]
    latest = recent[-1] if recent else None
    desired = latest.difficulty if latest else bounds.minimum
    if latest and latest.evidence_kind == "guided" and latest.correct:
        action, reason, message = (
            "independent_check",
            "guided_practice_completed",
            "حان دورك! جرّب سؤالًا جديدًا بنفسك.",
        )
    elif sum(event.correct is False for event in recent) >= 2 or any(
        event.hints_used >= 2 for event in recent
    ):
        desired -= 1
        action, reason, message = (
            "guided_practice",
            "repeated_errors_or_hints",
            "خلّنا نحل مثالًا خطوة بخطوة.",
        )
    elif latest and (
        not latest.correct
        or (
            latest.attempt_index > 1
            and any(
                not event.correct and event.challenge_id == latest.challenge_id
                for event in recent[:-1]
            )
        )
    ):
        action, reason, message = (
            "alternative_explanation",
            "incorrect_assessment",
            "خلّنا نشرح الفكرة بمثال مختلف.",
        )
    elif (
        latest
        and state.independent_count >= 2
        and state.mastery >= 0.80
        and latest == state.independent[-1]
        and all(
            event.correct and event.difficulty == desired
            for event in state.independent[-2:]
        )
        and desired < bounds.maximum
    ):
        desired += 1
        action, reason, message = (
            "harder_challenge",
            "consistent_independent_success",
            "أحسنت! جرّب تحدّيًا أصعب قليلًا.",
        )
    else:
        action = "independent_check"
        reason = "cold_start" if latest is None else "fresh_evidence_needed"
        message = "جرّب سؤالًا جديدًا بدون تلميحات لنرى ما فهمته."
    return Recommendation(
        action,
        reason,
        max(bounds.minimum, min(desired, bounds.maximum)),
        message,
        interest,
        tuple(sorted({event.challenge_id for event in graded})),
    )
