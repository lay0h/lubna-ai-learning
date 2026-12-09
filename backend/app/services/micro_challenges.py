"""Versioned Arabic missions and deterministic, server-owned rubric evaluation."""

import hashlib
import json
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter
from typing import Protocol

from pydantic import BaseModel, ConfigDict, StrictInt, StrictStr, ValidationError

RELEASE = "1.0.0"
PROMPT = "t15-closed-variants-v1"
STORIES = {
    "mystery": "مع لُبنى دليل صغير. ساعدها تكتشف السر!",
    "rescue": "تحتاج لُبنى مساعدتك قبل ما يختلط عليها الدليل.",
    "explorer": "يا مستكشف، خلّنا نجرّب فكرة جديدة مع لُبنى.",
}
BANK_DIR = Path(__file__).resolve().parents[3] / "curriculum/grade-4"
CONTENT = json.loads((BANK_DIR / "t15-missions-v1.json").read_text(encoding="utf-8"))
for skill_id, cases in json.loads((BANK_DIR / "t15-journey-cases-v1.json").read_text(encoding="utf-8")).items():
    CONTENT[skill_id].extend(cases)


@dataclass(frozen=True)
class Blueprint:
    skill: str
    lab: str
    role: str
    difficulty: int

    @property
    def template(self):
        return f"t15:{self.lab}:{self.role}"


class Generation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    variant: StrictStr
    storyline: StrictStr
    answer: StrictInt


class Provider(Protocol):
    model: str

    def run(self, context: dict) -> str: ...


@dataclass
class GenerationTrace:
    attempted: bool = False
    responded: bool = False
    accepted: bool = False
    error: str | None = None
    provider_ms: float | None = None
    usage: dict | None = None
    response_model: str | None = None
    duplicate: bool = False


def invoke(provider, context, trace):
    started = perf_counter()
    if trace is not None:
        trace.attempted = True
    try:
        if isinstance(provider, HostedProvider):
            return provider.request(context, trace)
        result = provider.run(context)
        if trace is not None:
            trace.responded = True
        return result
    except (ValueError, TypeError, KeyError, IndexError, OSError) as error:
        if trace is not None:
            reason = (
                "timeout"
                if isinstance(error, TimeoutError)
                or isinstance(getattr(error, "reason", None), TimeoutError)
                else "provider_error"
            )
            trace.error = "invalid_provider_envelope" if trace.responded else reason
        raise
    finally:
        if trace is not None:
            trace.provider_ms = round((perf_counter() - started) * 1000, 3)


class MockProvider:
    model = "deterministic-mock-v1"

    def run(self, context):
        selected = context["variants"][-1]
        return json.dumps(
            {
                "variant": selected["id"],
                "storyline": "explorer",
                "answer": selected["answer"],
            }
        )


@dataclass(frozen=True)
class HostedProvider:
    url: str
    model: str
    key: str
    timeout: float = 3.0

    def run(self, context):
        return self.request(context)

    def request(self, context, trace=None):
        v2 = context.get("generation_version") == "v2"
        payload = {
            "model": self.model,
            "temperature": 0,
            "max_completion_tokens": 300 if v2 else 160,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "Create one LUBNA mission proposal following the supplied JSON shape. "
                        "Compose new facts using the permitted parameters. Choose the exact short Arabic "
                        "voice pieces from the supplied list. Never supply an answer or add fields."
                    )
                    if v2
                    else (
                        "Compose an educational mission variant using only this closed schema: "
                        "variant (one supplied id), storyline (one supplied key), "
                        "answer (the supplied integer for that variant). Return JSON only. "
                        "Choose among the supplied fact scenarios. Never add arbitrary text."
                    ),
                },
                {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
            ],
        }
        request = urllib.request.Request(
            self.url,
            method="POST",
            data=json.dumps(payload).encode(),
            headers={
                "Authorization": f"Bearer {self.key}",
                "Content-Type": "application/json",
            },
        )

        # Do not forward the credential if the provider redirects.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *_args, **_kwargs):
                return None

        opener = urllib.request.build_opener(NoRedirect())
        with opener.open(request, timeout=self.timeout) as reply:
            if trace is not None:
                trace.responded = True
            body = reply.read(65537)
        if len(body) > 65536:
            raise ValueError("Oversize provider response")
        decoded = json.loads(body)
        if trace is not None and isinstance(decoded, dict):
            reported_model = decoded.get("model")
            if isinstance(reported_model, str) and re.fullmatch(
                r"[A-Za-z0-9.:_/-]{1,128}", reported_model
            ):
                trace.response_model = reported_model
        if (
            trace is not None
            and isinstance(decoded, dict)
            and isinstance(decoded.get("usage"), dict)
        ):
            reported = decoded["usage"]
            counts = {
                key: reported[key]
                for key in ("prompt_tokens", "completion_tokens", "total_tokens")
                if type(reported.get(key)) is int and reported[key] >= 0
            }
            trace.usage = counts or None
        return decoded["choices"][0]["message"]["content"]


def provider_for(settings):
    if settings.t15_provider == "mock":
        return MockProvider()
    if settings.t15_provider == "hosted" and settings.t15_api_key:
        return HostedProvider(
            settings.t15_url,
            settings.t15_model,
            settings.t15_api_key.get_secret_value(),
        )
    return None


def fingerprint(skill, case):
    # A change to story, answer order, level, or role is not fresh evidence.
    return hashlib.sha256(f"t15:{skill}:{case['id']}".encode()).hexdigest()


def render(
    blueprint,
    case,
    story,
    *,
    theme=None,
    source="authored",
    model=None,
    validation="verified-bank",
):
    choices = case["options"]
    if len(choices) != 3 or len(set(choices)) != 3 or case["answer"] not in range(3):
        raise ValueError("Authored unique options and exactly one answer are required")
    turn = int(fingerprint(blueprint.skill, case)[0], 16) % 3
    ordering = [(turn + index) % 3 for index in range(3)]
    parts = [
        {
            "id": "decision",
            "type": "single",
            "label": case.get("decision_label", "اختر القرار الذي يناسب الدليل."),
            "options": [
                {"id": f"o{index}", "label": choices[original]}
                for index, original in enumerate(ordering)
            ],
        }
    ]
    key = {"decision": f"o{ordering.index(case['answer'])}"}
    if number := case.get("numeric"):
        parts[0] = {
            "id": "decision",
            "type": "number",
            "label": number["prompt"],
            "options": [],
        }
        key["decision"] = number["answer"]
    if blueprint.difficulty >= 2:
        clue_order = [(turn + 1) % 3, (turn + 2) % 3, turn]
        parts.append(
            {
                "id": "clues",
                "type": "set",
                "label": "حدّد الدليلين اللذين يدعمان قرارك.",
                "options": [
                    {"id": f"c{index}", "label": case["clues"][original]}
                    for index, original in enumerate(clue_order)
                ],
            }
        )
        key["clues"] = sorted(
            f"c{i}" for i, original in enumerate(clue_order) if original != 2
        )
    if blueprint.difficulty == 3:
        parts.append(
            {
                "id": "verify",
                "type": "single",
                "label": "وش الخطوة التي تتأكد بها من قرارك؟",
                "options": [
                    {"id": f"v{i}", "label": case["verify"][original]}
                    for i, original in enumerate(ordering)
                ],
            }
        )
        key["verify"] = f"v{ordering.index(0)}"
    public = {
        "schema_version": 1,
        "fingerprint": fingerprint(blueprint.skill, case),
        "lab_id": blueprint.lab,
        "skill_id": blueprint.skill,
        "objective_id": blueprint.skill,
        "template_id": blueprint.template,
        "template_version": "1",
        "rubric_id": "t15-objective-parts",
        "rubric_version": "1",
        "curriculum_version": RELEASE,
        "difficulty": blueprint.difficulty,
        "mode": blueprint.role,
        "story": STORIES[story],
        "instructions": case["scenario"],
        "parts": parts,
        "theme": theme,
        "illustrative": blueprint.lab == "visual_intelligence",
        "hint_available": blueprint.role == "guided",
    }
    private = {"answer": key, "hint": case["hint"], "explanation": case["explanation"]}
    provenance = {
        "source": source,
        "model": model,
        "prompt_version": PROMPT if model else None,
        "validation": validation,
        "case_id": case["id"],
    }
    return public, private, provenance


def balance_variants(blueprint):
    if blueprint.skill != "t13-class-balance":
        return []
    # The two counts and object family are immutable question facts. Each
    # combination is a different dataset and has a server-calculated key.
    variants = []
    for topic, large, small in (
        ("بطاقات الفريق", 18, 7),
        ("صور الميداليات", 15, 6),
        ("صور الجوائز", 13, 4),
        ("صور الشارات", 11, 3),
    ):
        missing = large - small
        variants.append(
            {
                "id": f"balanced-extra-{large}-{small}",
                "scenario": (
                    f"في تحدّي {topic}، عدد الفئة الأولى {large} والثانية {small}. "
                    "عندك صور جديدة للفئة الأصغر، ونبغى العدد نفسه للفئتين."
                ),
                "options": [str(missing), str(small), str(large)],
                "answer": 0,
                "numeric": {
                    "prompt": "كم صورة جديدة تضيف للفئة الأصغر؟",
                    "answer": str(missing),
                },
                "clues": [
                    f"العدد الأكبر {large}.",
                    f"العدد الأصغر {small}.",
                    "اسم المجموعة يغيّر العدد.",
                ],
                "verify": [
                    "أجمع الإضافة مع العدد الأصغر وأقارن المجموع بالعدد الأكبر.",
                    "أغيّر اسم الفئة.",
                    "أستخدم صور الاختبار في التدريب.",
                ],
                "hint": "احسب الفرق بين العدد الأكبر والعدد الأصغر.",
                "explanation": f"الفرق هو {missing}. بإضافته إلى {small} يصبح العدد {large} في الفئتين.",
                "themes": ["football"],
            }
        )
    return variants


def reference_answer(case):
    return int(case["numeric"]["answer"]) if "numeric" in case else case["answer"]


def choose(
    blueprint, used, provider=None, *, theme=None, missing_key=False, trace=None
):
    bank = CONTENT.get(blueprint.skill, [])
    available = [
        case for case in bank if fingerprint(blueprint.skill, case) not in used
    ]
    available.sort(key=lambda case: (
        theme not in case.get("themes", []), case["id"].startswith("journey-"), case["id"],
    ))
    selected = available[0] if available else None
    storyline = "rescue" if blueprint.role == "guided" else "mystery"
    validation = "missing-key-fallback" if missing_key else "verified-bank"
    source, model = "authored", None
    extra = [
        case
        for case in balance_variants(blueprint)
        if fingerprint(blueprint.skill, case) not in used
    ]
    if provider is not None and (available or extra):
        variants = {case["id"]: case for case in [*available[:3], *extra[:2]]}
        try:
            output = invoke(
                provider,
                {
                    "lab": blueprint.lab,
                    "skill": blueprint.skill,
                    "role": blueprint.role,
                    "difficulty": blueprint.difficulty,
                    "storylines": list(STORIES),
                    "variants": [
                        {
                            "id": case["id"],
                            "scenario": case["scenario"],
                            "answer": reference_answer(case),
                        }
                        for case in variants.values()
                    ],
                },
                trace,
            )
            if not isinstance(output, str) or len(output) > 1024:
                raise ValueError("Invalid generation length")
            proposed = Generation.model_validate_json(output)
            case = variants.get(proposed.variant)
            if trace is not None and any(
                candidate["id"] == proposed.variant
                and fingerprint(blueprint.skill, candidate) in used
                for candidate in [*bank, *balance_variants(blueprint)]
            ):
                trace.duplicate = True
                trace.error = "duplicate_facts"
            if case is None or proposed.storyline not in STORIES:
                if trace is not None and trace.error is None:
                    trace.error = "invalid_v1_variant"
                raise ValueError("Variant or style is outside the verified catalogue")
            if proposed.answer != reference_answer(case):
                if trace is not None:
                    trace.error = "v1_key_mismatch"
                raise ValueError("Proposal disagrees with the verified key")
        except ValidationError:
            validation = "generation-rejected-fallback"
            if trace is not None:
                trace.error = "malformed_proposal"
        except (ValueError, TypeError, KeyError, IndexError, OSError):
            validation = "generation-rejected-fallback"
            if trace is not None and trace.error is None:
                trace.error = "invalid_v1_proposal"
        else:
            if trace is not None:
                trace.accepted = True
            selected, storyline = case, proposed.storyline
            source = "mock-llm" if isinstance(provider, MockProvider) else "live-llm"
            model = provider.model
            validation = "verified-closed-variant"
    if selected is None:
        return None
    return render(
        blueprint,
        selected,
        storyline,
        theme=theme,
        source=source,
        model=model,
        validation=validation,
    )


def grade(public, private, answer):
    if set(answer) != set(private["answer"]):
        raise ValueError("Missing or unsupported answer parts")
    normalized = {}
    count = 0
    for part in public["parts"]:
        key = part["id"]
        value = answer[key]
        allowed = {option["id"] for option in part["options"]}
        if part["type"] == "set":
            if (
                not isinstance(value, list)
                or len(value) != 2
                or len(set(value)) != 2
                or not set(value) <= allowed
            ):
                raise ValueError("Select two distinct supported clues")
            value = sorted(value)
        elif part["type"] == "number":
            if not isinstance(value, str) or not re.fullmatch(r"[0-9]{1,3}", value):
                raise ValueError("Enter a whole number.")
            value = str(int(value))
        elif not isinstance(value, str) or value not in allowed:
            raise ValueError("Invalid option")
        normalized[key] = value
        count += value == private["answer"][key]
    return normalized, count, len(public["parts"])


def reflection_category(text):
    # Classify a few explicit self-reflection cues locally. Never send open text
    # to a hosted provider or treat the category as a learner judgment.
    confidence = bool(re.search(r"ما فهم|مو متأكد|محتار|لأن|لان|دليل", text))
    return "reasoning" if confidence else "another-example"


def formative_feedback(category, provider):
    prompts = {
        "reasoning": "وش الدليل الذي خلّاك تختار هذه الفكرة؟ جرّب تذكر دليلًا واحدًا.",
        "another-example": "جرّب تجرب الفكرة مع مثال ثاني. وش الشيء اللي يبقى نفسه؟",
    }
    # Provider chooses an approved feedback move, with no learner text or score.
    if provider is not None and not isinstance(provider, MockProvider):
        try:
            output = provider.run(
                {
                    "purpose": "Choose one approved formative feedback move",
                    "storylines": ["explorer"],
                    "variants": [
                        {"id": key, "scenario": text, "answer": 0}
                        for key, text in prompts.items()
                    ],
                }
            )
            if isinstance(output, str) and len(output) <= 1024:
                proposal = Generation.model_validate_json(output)
                if (
                    proposal.storyline == "explorer"
                    and proposal.answer == 0
                    and proposal.variant in prompts
                ):
                    return prompts[proposal.variant]
        except (ValueError, TypeError, KeyError, IndexError, OSError, ValidationError):
            pass
    return prompts[category]
