"""Compose bounded Arabic missions from model-proposed task facts."""

import json
from itertools import product

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, ValidationError

from app.services.micro_challenges import (
    GenerationTrace,
    MockProvider,
    choose,
    fingerprint,
    invoke,
    render,
)

PROMPT = "t15-trusted-facts-v2"
OPENINGS = {
    "mystery": "يا مستكشف، عندي لغز صغير!",
    "rescue": "أنا لُبنى، أحتاج مساعدتك في مهمّة إنقاذ!",
    "explorer": "أنا لُبنى، تعال نستكشف الدليل سوا!",
    "experiment": "جهّز أدواتك، عندنا تجربة جديدة!",
}
MISSIONS = {
    "guided": ["نفكّر فيها خطوة خطوة.", "خلّنا نجرّب مع بعض."],
    "independent": ["جرّب بنفسك، وخذ وقتك.", "شوف الدليل واختر قرارك."],
    "followup": ["عندي دليل جديد، وش تلاحظ؟", "خلّنا نجرّب الفكرة في موقف جديد."],
}
DISCOVER_SITES = {
    "garden": "حديقة المدرسة",
    "space": "محطة الفضاء",
    "rowing": "نادي التجديف",
    "museum": "متحف الحي",
}
LEARNED_TOOLS = {
    "plants": "يصنّف صور النباتات من أمثلة مصنّفة",
    "visits": "يتوقّع عدد الزيارات من أنماط الأسابيع السابقة",
    "voice": "يميّز بين الأصوات من تسجيلات تدرّب عليها",
    "notes": "يفرز الملاحظات حسب الموضوع بعد التدرّب على أمثلة",
}
RULE_TOOLS = {
    "light": "يشغّل الضوء كل يوم في السادسة",
    "counter": "يزيد العدّاد واحدًا عند كل ضغطة",
    "timer": "يحوّل الثواني إلى دقائق بقسمة العدد على ستين",
    "password": "يفتح درج الأدوات عند إدخال الرمز الصحيح",
}
LANGUAGE = {
    "مفتاح": [
        (
            "البيانو",
            "ضغطت سلمى مفتاح البيانو فسمعت نغمة",
            "زر يعزف نغمة",
            "أداة لفتح الباب",
        ),
        (
            "قفل",
            "وضعت سلمى المفتاح في القفل ففتح الباب",
            "أداة لفتح الباب",
            "زر يعزف نغمة",
        ),
    ],
    "جناح": [
        ("طيران", "حرّك الصقر جناحه ثم طار", "جزء من جسم الطائر", "قسم داخل مبنى"),
        (
            "معرض",
            "زار الأطفال جناح الروبوتات داخل المعرض",
            "قسم داخل مبنى",
            "جزء من جسم الطائر",
        ),
    ],
    "ورقة": [
        ("شجرة", "سقطت ورقة صفراء من غصن الشجرة", "جزء من نبات", "صفحة للكتابة"),
        (
            "دفتر",
            "كتبت هند اسم اللون على ورقة من دفترها",
            "صفحة للكتابة",
            "جزء من نبات",
        ),
    ],
}
PROMPT_TASKS = {
    "recycling": "فرز النفايات في المدرسة",
    "water": "ترشيد الماء في البيت",
    "astronomy": "مراقبة القمر",
    "plants": "العناية بشتلة",
}
AUDIENCES = {
    "grade4": "طلاب الصف الرابع",
    "families": "العائلات",
    "friends": "أصدقاء النادي",
}
FORMATS = {
    "two_points": "نقطتين قصيرتين",
    "three_rows": "جدول من ثلاثة صفوف",
    "short_card": "بطاقة من جملة واحدة",
}
DATASETS = {
    "football": ("لاعبين", "حكّام"),
    "gaming": ("يد تحكّم", "لوحة مفاتيح"),
    "wildlife": ("سناجب", "أرانب"),
}

# One reference skill per released world. Other T13 skills retain the existing bank.
SKILLS = {
    "DA-01": (
        "discover_ai",
        {
            "site": list(DISCOVER_SITES),
            "learned_tool": list(LEARNED_TOOLS),
            "rule_tool": list(RULE_TOOLS),
        },
    ),
    "t13-class-balance": (
        "visual_intelligence",
        {
            "large": list(range(24, 43, 3)),
            "small": list(range(9, 19, 3)),
            "dataset": list(DATASETS),
        },
    ),
    "t13-word-context": (
        "language_lab",
        {
            "word": list(LANGUAGE),
            "cue": [value[0] for entries in LANGUAGE.values() for value in entries],
        },
    ),
    "t13-claim-status": (
        "ai_detective",
        {
            "claim": [21, 24, 27, 30, 33],
            "reading": [21, 24, 27, 30, 33],
            "source": ["today", "unrelated"],
        },
    ),
    "t13-prompt-improvement": (
        "prompt_lab",
        {
            "goal": list(PROMPT_TASKS),
            "audience": list(AUDIENCES),
            "format": list(FORMATS),
        },
    ),
}


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    skill: StrictStr
    difficulty: StrictInt
    opening: StrictStr
    mission: StrictStr
    facts: dict[StrictStr, StrictInt | StrictStr] = Field(min_length=2, max_length=3)


class Rejected(ValueError):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def case_from_facts(blueprint, facts):
    skill = blueprint.skill
    if skill == "DA-01":
        site = DISCOVER_SITES[facts["site"]]
        learned = LEARNED_TOOLS[facts["learned_tool"]]
        fixed = RULE_TOOLS[facts["rule_tool"]]
        scenario = (
            f"في {site} جهاز {learned}، وجهاز آخر {fixed}. أيهما يستفيد من نمط تعلّمه؟"
        )
        options = [learned, fixed, "المكان نفسه"]
        clues = [
            "الجهاز الأول يستفيد من أمثلة سابقة.",
            "الجهاز الثاني يتبع طريقة ثابتة.",
        ]
        explanation = (
            "ابحث عن الأمثلة التي تغيّر التوقع، وقارنها بخطوات القاعدة الثابتة."
        )
        canonical = [facts["learned_tool"], facts["rule_tool"]]
    elif skill == "t13-class-balance":
        large, small = facts["large"], facts["small"]
        if large - small < 6:
            raise Rejected("invalid_facts")
        first, second = DATASETS[facts["dataset"]]
        count = large - small
        scenario = f"نموذج لُبنى تدرّب على {large} صورة لفئة {first} و{small} لفئة {second}. كم صورة جديدة تضيف للفئة الأصغر ليصبح العدد متساويًا؟"
        options = [str(count), str(count + 1), str(count + 2)]
        clues = [
            f"الفئة الأولى فيها {large} صورة.",
            f"الفئة الثانية فيها {small} صورة.",
        ]
        explanation = f"الفرق {count} صور. بعد الإضافة يصبح العدد {large} لكل فئة."
        # The same counts in football, gaming or wildlife measure the same calculation.
        canonical = [large, small]
    elif skill == "t13-word-context":
        word, cue = facts["word"], facts["cue"]
        item = next((entry for entry in LANGUAGE[word] if entry[0] == cue), None)
        if item is None:
            raise Rejected("invalid_facts")
        _, sentence, correct, distractor = item
        scenario = f"اقرأ «{sentence}». وش معنى «{word}» هنا؟"
        options = [correct, distractor, "رقم في نتيجة المباراة"]
        clues = [f"الجملة فيها كلمة «{cue}».", "نقرأ الجملة كاملة قبل اختيار المعنى."]
        explanation = f"كلمة «{cue}» في الجملة تدل على أن المقصود هو {correct}."
        canonical = [word, cue]
    elif skill == "t13-claim-status":
        claim, reading, source = facts["claim"], facts["reading"], facts["source"]
        if source == "today":
            evidence = f"ميزان المختبر سجّل {reading} غرامًا للعيّنة نفسها اليوم."
            index = 0 if claim == reading else 1
            source_clue = "القياس يخص العيّنة نفسها واليوم نفسه."
            canonical = ["same_sample", *sorted((claim, reading))]
        else:
            evidence = f"البطاقة تسجّل {reading} غرامًا لعيّنة ثانية."
            index = 2
            source_clue = "البطاقة تقيس عيّنة ثانية."
            canonical = ["other_sample"]
        scenario = f"قال مساعد إن كتلة عيّنة اليوم {claim} غرامًا. {evidence} ما علاقة الدليل بالادعاء؟"
        options = ["يدعم الادعاء", "يناقض الادعاء", "لا يكفي للتحقّق"]
        options.insert(0, options.pop(index))
        clues = [source_clue, f"الادعاء يذكر {claim} غرامًا للعيّنة الأولى."]
        explanation = f"{source_clue} لهذا فالدليل {options[0]}."
    else:
        goal, audience, shape = (facts["goal"], facts["audience"], facts["format"])
        topic, reader, form = PROMPT_TASKS[goal], AUDIENCES[audience], FORMATS[shape]
        other_shape = next(label for key, label in FORMATS.items() if key != shape)
        scenario = f"تحتاج لُبنى شرحًا عن {topic} يناسب {reader} ويأتي في {form}. أي طلب يحقق الشروط كلها؟"
        options = [
            f"اشرح {topic} بما يناسب {reader} في {form}.",
            f"اشرح {topic} بما يناسب {reader} في {other_shape}.",
            f"اشرح {topic} في {form} من دون تحديد القرّاء.",
        ]
        clues = [f"الشرح موجّه إلى {reader}.", f"شكل الشرح المطلوب هو {form}."]
        explanation = f"الطلب المناسب يحدد الموضوع والقرّاء ويطلب {form}."
        canonical = [goal, audience, shape]

    # Wording, learning phase, difficulty and placeholder artwork never affect identity.
    case = {
        "id": "facts-v2:"
        + json.dumps(canonical, ensure_ascii=False, separators=(",", ":")),
        "scenario": scenario,
        "options": options,
        "answer": 0,
        "clues": [*clues, "لون إطار الشاشة يحدد الإجابة."],
        "verify": [
            "أقارن قراري بالدليل المذكور في المهمّة.",
            "أختار أطول إجابة دائمًا.",
            "أتجاهل الدليل وأكرر اختياري.",
        ],
        "hint": clues[0],
        "explanation": explanation,
    }
    if skill == "t13-class-balance":
        case["numeric"] = {"prompt": "اكتب عدد الصور الإضافية.", "answer": options[0]}
    return case


def fresh_domains(blueprint, used, theme):
    _, schema = SKILLS[blueprint.skill]
    names = list(schema)
    batches = {}
    for values in product(*schema.values()):
        facts = dict(zip(names, values, strict=True))
        if theme in DATASETS and "dataset" in facts and facts["dataset"] != theme:
            continue
        try:
            case = case_from_facts(blueprint, facts)
        except Rejected:
            continue
        if fingerprint(blueprint.skill, case) not in used:
            batches.setdefault(values[0], []).append(facts)
    if not batches:
        return None
    groups = list(batches.values())
    rows = groups[len(used) % len(groups)]
    # Offer a domain in which every combination is valid and fresh. The
    # provider chooses the fields independently without receiving prior attempts
    # or a catalogue of prewritten questions.
    fresh = {tuple(row[name] for name in names) for row in rows}
    permitted = {name: [rows[0][name]] for name in names}
    for name in names:
        for value in dict.fromkeys(row[name] for row in rows):
            if value in permitted[name]:
                continue
            permitted[name].append(value)
            if not all(
                combination in fresh for combination in product(*permitted.values())
            ):
                permitted[name].pop()
    return permitted


def context_for(blueprint, domains, action):
    voices = ["mystery", "rescue", "explorer", "experiment"]
    if blueprint.role == "guided":
        voices = ["rescue", "experiment"]
    return {
        "generation_version": "v2",
        "lab": blueprint.lab,
        "skill": blueprint.skill,
        "difficulty": blueprint.difficulty,
        "instructional_mode": blueprint.role,
        "instructional_action": action
        if action
        in {
            "alternative_explanation",
            "guided_practice",
            "independent_check",
            "harder_challenge",
        }
        else None,
        "json_shape": {
            "skill": blueprint.skill,
            "difficulty": blueprint.difficulty,
            "opening": "one exact opening string",
            "mission": "one exact mission string",
            "facts": "one value per field from permitted_facts; do not include an answer",
        },
        "permitted_facts": domains,
        "openings": [OPENINGS[key] for key in voices],
        "missions": MISSIONS[blueprint.role],
    }


class MockV2Provider(MockProvider):
    model = "deterministic-mock-v2"

    def run(self, context):
        return json.dumps(
            {
                "skill": context["skill"],
                "difficulty": context["difficulty"],
                "opening": context["openings"][0],
                "mission": context["missions"][-1],
                "facts": {
                    field: values[-1]
                    for field, values in context["permitted_facts"].items()
                },
            },
            ensure_ascii=False,
        )


def generate(
    blueprint,
    used,
    provider=None,
    *,
    version="v1",
    theme=None,
    missing_key=False,
    action=None,
    trace=None,
):
    if version == "v1":
        return choose(
            blueprint, used, provider, theme=theme, missing_key=missing_key, trace=trace
        )
    trace = trace if trace is not None else GenerationTrace()
    scope = SKILLS.get(blueprint.skill)
    failure = "unsupported_v2_skill"
    if (
        scope is not None
        and scope[0] == blueprint.lab
        and 1 <= blueprint.difficulty <= 3
        and blueprint.role in MISSIONS
    ):
        failure = "missing_api_key" if missing_key else "bank_only"
        if provider is not None:
            domains = fresh_domains(blueprint, used, theme)
            failure = "no_fresh_facts"
            if domains is not None:
                context = context_for(blueprint, domains, action)
                try:
                    raw = invoke(provider, context, trace)
                    if not isinstance(raw, str) or len(raw) > 2048:
                        raise Rejected("malformed_proposal")
                    proposal = Proposal.model_validate_json(raw)
                    if (proposal.skill, proposal.difficulty) != (
                        blueprint.skill,
                        blueprint.difficulty,
                    ):
                        raise Rejected("scope_mismatch")
                    if (
                        proposal.opening not in context["openings"]
                        or proposal.mission not in context["missions"]
                    ):
                        raise Rejected("unsafe_or_unapproved_language")
                    if set(proposal.facts) != set(domains) or any(
                        value not in scope[1][key]
                        for key, value in proposal.facts.items()
                    ):
                        raise Rejected("invalid_facts")
                    case = case_from_facts(blueprint, proposal.facts)
                    if fingerprint(blueprint.skill, case) in used:
                        trace.duplicate = True
                        raise Rejected("duplicate_facts")
                    if any(
                        value not in domains[key]
                        for key, value in proposal.facts.items()
                    ):
                        raise Rejected("out_of_window")
                    public, private, provenance = render(
                        blueprint,
                        case,
                        "mystery",
                        theme=theme,
                        model=trace.response_model or provider.model,
                        source="mock-llm"
                        if isinstance(provider, MockProvider)
                        else "live-llm",
                        validation="verified-trusted-facts",
                    )
                except ValidationError:
                    failure = "malformed_proposal"
                except Rejected as error:
                    failure = error.reason
                except (ValueError, TypeError, KeyError, IndexError, OSError):
                    failure = trace.error or "invalid_facts"
                else:
                    trace.accepted = True
                    public["story"] = f"{proposal.opening} {proposal.mission}"
                    public["template_version"] = "2"
                    provenance.update(
                        generation_version="v2",
                        requested_model=provider.model,
                        prompt_version=PROMPT,
                        facts=proposal.facts,
                        genuinely_generated=True,
                        deterministic_key=True,
                    )
                    return public, private, provenance
    trace.error = failure if failure != "bank_only" else None
    fallback = choose(blueprint, used, theme=theme)
    if fallback is not None:
        fallback[2].update(
            generation_version="v2",
            genuinely_generated=False,
            validation=f"{failure.replace('_', '-')}-fallback",
        )
    return fallback
