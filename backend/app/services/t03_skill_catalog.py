"""Internal skill metadata for the versions that write T03 evidence."""

from dataclasses import dataclass


@dataclass(frozen=True)
class ActivitySkills:
    lab_id: str
    lesson_id: str
    activity_id: str
    curriculum_version: str
    objectives: tuple[str, ...]
    assessable_task: str | None
    rubric_version: str | None = None
    difficulty: int | None = None
    primary_objective: str | None = None
    skill_aliases: tuple[tuple[str, str], ...] = ()
    legacy_kind: str | None = None
    evidence_release: str | None = None

    @property
    def scoring_version(self) -> str | None:
        if self.assessable_task is None:
            return None
        return self.rubric_version or f"t03:{self.curriculum_version}:{self.lesson_id}"

    def skill_for(self, objective_id: str) -> str:
        aliases = dict(self.skill_aliases)
        if objective_id in aliases:
            return aliases[objective_id]
        if self.lab_id == "language_lab":
            # Language packs reuse keys such as "context" for different targets.
            return f"language-lab.{self.lesson_id}.{objective_id}"
        return objective_id


DISCOVERY = "discover_ai"
VISION = "visual_intelligence"
LANGUAGE = "language_lab"
DETECTIVE = "ai_detective"
PROMPT = "prompt_lab"
RGB = "visual-intelligence.g4.l01-how-ai-sees.colour-lab"

# Keep persisted IDs intact. A missing difficulty stays null until the owner
# reviews the bank. A generated scoring version identifies existing code and
# content, and makes no claim of an approved assessment rubric.
ACTIVITIES = (
    ActivitySkills(
        DISCOVERY,
        "human-vs-ai",
        "discover-ai.human-vs-ai",
        "1.0.0",
        ("DA-02",),
        "Compare the abilities of humans and AI.",
        "da-human-1",
        legacy_kind="formative",
    ),
    ActivitySkills(
        DISCOVERY,
        "responsible-ai",
        "discover-ai.responsible-ai",
        "1.0.0",
        ("DA-03",),
        "Choose a responsible response to an AI scenario.",
        "da-responsible-1",
        legacy_kind="formative",
    ),
    ActivitySkills(
        DISCOVERY,
        "ai-around-me",
        "discover-ai.ai-around-me",
        "1.0.0",
        ("DA-01",),
        "Classify familiar examples as AI or non-AI.",
        "da-around-1",
        1,
        legacy_kind="independent",
    ),
    ActivitySkills(
        DISCOVERY,
        "ai-around-me",
        "discover-ai.ai-around-me",
        "1.1.0-draft.da01.visual.1",
        ("DA-01",),
        "Distinguish AI from fixed behavior in everyday examples.",
        evidence_release="1.0.0",
    ),
    ActivitySkills(
        DISCOVERY,
        "human-vs-ai",
        "discover-ai.human-vs-ai",
        "1.1.0-draft.da02.visual.1",
        ("DA-02",),
        "Choose whether a human, AI, or both can do the described task.",
        evidence_release="1.0.0",
    ),
    ActivitySkills(
        DISCOVERY,
        "responsible-ai",
        "discover-ai.responsible-ai",
        "1.1.0-draft.da03.visual.1",
        ("DA-03",),
        "Choose a safe and responsible action in a familiar situation.",
        evidence_release="1.0.0",
    ),
    ActivitySkills(
        DISCOVERY,
        "explorer-challenge",
        "discover-ai.explorer-challenge",
        "1.1.0-draft.da04.visual.1",
        ("DA-04",),
        "Choose an action and a reason for each scenario.",
        rubric_version="1.1.0-draft.da04.1",
        evidence_release="1.0.0",
    ),
    ActivitySkills(
        VISION,
        "how-ai-sees",
        RGB,
        "1.0.0",
        ("VI-02",),
        "Mix RGB light to match a target.",
        difficulty=1,
        legacy_kind="formative",
    ),
    ActivitySkills(
        VISION,
        "how-ai-sees",
        RGB,
        "1.1.0",
        ("VI-01", "VI-02", "VI-03"),
        "Identify pixels, mix RGB light, and compare image detail.",
        "vi-l01-rubric-1",
    ),
    *(
        ActivitySkills(VISION, key, key, "1.2.0", objectives, task, "t15-missions-v1")
        for key, objectives, task in (
            ("vi-train-model", ("t13-label-quality", "t13-prediction-errors"),
             "Identify a useful training label and a held-out test result."),
            ("why-ai-makes-mistakes", ("t13-class-balance",),
             "Compare class coverage using the same test examples."),
            ("vi-vision-mission", ("VI-02", "t13-label-quality", "t13-prediction-errors",
                                  "t13-class-balance"),
             "Apply the visual lab concepts to distinct authored cases."),
        )
    ),
    ActivitySkills(
        LANGUAGE,
        "language-journey",
        "language-journey-starter",
        "1.0.0-draft.ll05.journey.1",
        (),
        None,
    ),
    ActivitySkills(
        LANGUAGE,
        "ll-01",
        "ll01-language",
        "1.0.0-draft.ll01.1",
        ("text_parts", "subwords", "order", "representation"),
        "Identify parts of text, their order, and how they are represented.",
    ),
    ActivitySkills(
        LANGUAGE,
        "patterns",
        "ll02-library",
        "1.0.0-draft.ll02.library.1",
        ("frequency", "relationship", "data_change", "limits"),
        "Compare word counts and relationships across books.",
    ),
    ActivitySkills(
        LANGUAGE,
        "context",
        "ll03-context",
        "1.0.0-draft.ll03.context.1",
        ("meaning", "clue", "change", "clarify"),
        "Use the surrounding words to identify a meaning or ask for clarification.",
        skill_aliases=(("meaning", "t13-word-context"),),
    ),
    ActivitySkills(
        LANGUAGE,
        "prediction",
        "ll04-simple-reply",
        "1.1.0-draft.ll04.reply.1",
        ("context", "frequency", "limits", "next_word"),
        "Choose a likely continuation using the words before it.",
        skill_aliases=(("next_word", "t13-word-prediction"),),
    ),
    ActivitySkills(
        LANGUAGE,
        "ll-transfer",
        "ll05-final-challenge",
        "1.0.0-draft.ll05.final.1",
        ("context", "patterns", "reply", "text_parts"),
        "Apply the four Language Lab concepts in fresh challenges.",
    ),
    *(
        ActivitySkills(
            DETECTIVE,
            f"t11v2-{station}",
            "t11-v2-investigation",
            "t11-v2-proposal.1",
            ("AD-V2-CLAIM-JUDGMENT", objective),
            f"Use {stimulus} to judge a claim.",
            primary_objective="AD-V2-CLAIM-JUDGMENT",
            skill_aliases=(("AD-V2-CLAIM-JUDGMENT", "t13-claim-status"),),
        )
        for station, objective, stimulus in (
            ("science", "AD-V2-EVIDENCE-SUFFICIENCY", "a source"),
            ("visual", "AD-V2-VISUAL-OBSERVATION", "an observation"),
            ("numbers", "AD-V2-NUMERIC-VERIFICATION", "a number tool"),
        )
    ),
    ActivitySkills(
        DETECTIVE, "t11v2-secret", "t11-v2-secret", "t11-v2-proposal.1", (), None
    ),
    *(
        ActivitySkills(
            PROMPT,
            lesson,
            f"prompt-lab.{lesson}",
            "t12-v2-proposal.1",
            objectives,
            task,
            primary_objective=objectives[0],
            skill_aliases=aliases,
        )
        for lesson, objectives, task, aliases in (
            (
                "different-prompts",
                ("PL-V2-COMPARE",),
                "Compare replies for the same task.",
                (),
            ),
            (
                "add-context",
                ("PL-V2-CONTEXT",),
                "Choose a useful detail to add to a prompt.",
                (("PL-V2-CONTEXT", "t13-prompt-context"),),
            ),
            (
                "create-prompt",
                ("PL-V2-BUILD",),
                "Build a prompt from predefined parts.",
                (),
            ),
            (
                "prompt-coach",
                ("PL-V2-WRITE",),
                "Write a prompt using optional hints.",
                (),
            ),
            (
                "refine-compare",
                ("PL-V2-REVISE", "PL-V2-VERIFY", "PL-V2-AGENCY"),
                "Revise a prompt and explain the changes.",
                (),
            ),
        )
    ),
)

ACTIVITY_BY_VERSION = {
    (
        entry.lesson_id,
        entry.activity_id,
        entry.evidence_release or entry.curriculum_version,
        entry.curriculum_version,
    ): entry
    for entry in ACTIVITIES
}


def activity_skills(
    lesson_id: str, activity_id: str, release: str, version: str
) -> ActivitySkills | None:
    return ACTIVITY_BY_VERSION.get((lesson_id, activity_id, release, version))
