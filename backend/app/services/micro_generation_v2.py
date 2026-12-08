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


def discover_item(facts, level):
    site = DISCOVER_SITES[facts["site"]]
    learned = LEARNED_TOOLS[facts["learned_tool"]]
    fixed = RULE_TOOLS[facts["rule_tool"]]
    stem = f"في {site} جهاز أ {learned}. جهاز ب {fixed}."
    clues = [
        "أ تعلّم من أمثلة سابقة.",
        "ب يعمل بالقاعدة نفسها ما دامت إعداداته ثابتة.",
        "كل تشغيل جديد يدرّب الجهاز تلقائيًا.",
    ]
    if level == 1:
        decision = "أي جهاز تعلّم من أمثلة؟"
        options = [
            "أ وحده؛ لأنه تدرب على أمثلة.",
            "ب وحده؛ لأنه يعطي نتيجة عند تشغيله.",
            "أ وب؛ فكلاهما يعمل تلقائيًا.",
        ]
        explanation = "أ تدرب على أمثلة. ب يعمل تلقائيًا، لكن هذا لا يعني أنه تعلّم."
    elif level == 2:
        stem += " درّبت لُبنى أ من جديد بأمثلة مختلفة، ولم تغيّر إعدادات ب."
        decision = "إذا كرّرنا الاختبار بالطريقة نفسها، فأي جهاز قد يعطي نتيجة مختلفة بسبب التدريب؟"
        options = [
            "قد تتغيّر نتيجة أ وحده.",
            "قد تتغيّر نتيجة ب وحده.",
            "قد تتغيّر نتيجة الجهازين.",
        ]
        explanation = "قد يغيّر التدريب نتيجة أ. عند تكرار الاختبار بالطريقة نفسها، يعمل ب بالقاعدة نفسها."
    else:
        decision = "أي خطة تختبر إن كان التدريب نفسه قد غيّر نتيجة أ؟"
        options = [
            "أجرّب المثال نفسه قبل تدريب أ وبعده.",
            "أجرّب مثالين مختلفين، واحدًا قبل التدريب وواحدًا بعده.",
            "أجرّب المثال نفسه مرتين بعد التدريب.",
        ]
        explanation = "استخدم المثال نفسه وقارن النتيجة قبل التدريب وبعده؛ عندها تغيّر التدريب وحده."
    verify = [
        "استعمال المثال نفسه يجعل المقارنة أعدل.",
        "تغيير المثال مع التدريب يكشف أيّهما غيّر النتيجة.",
        "تكرار الاختبار بعد التدريب يكفي لمعرفة النتيجة قبله.",
    ]
    return stem, decision, options, clues, verify, explanation


def balance_item(facts, level):
    large, small = facts["large"], facts["small"]
    first, second = DATASETS[facts["dataset"]]
    gap = large - small
    stem = f"لدى لُبنى {large} صورة مختلفة من فئة «{first}» و{small} من فئة «{second}»."
    if level == 1:
        decision = "كم صورة جديدة تضيف إلى الفئة الأصغر ليتساوى العدد؟"
        options = [str(gap), str(gap - 1), str(gap + 1)]
        explanation = f"الفرق {gap}. بعد الإضافة توجد {large} صورة من كل فئة."
    elif level == 2:
        stem += " تريد لُبنى تساوي الفئتين مع الاحتفاظ بكل الصور الحالية."
        decision = "أي تعديل يحقّق الشرطين؟"
        options = [
            f"أضيف {gap} إلى «{second}».",
            f"أضيف {gap} إلى «{first}».",
            f"أحذف {gap} من «{first}».",
        ]
        explanation = f"الإضافة إلى الفئة الأصغر تجعل العدد {large} في كل فئة. الحذف يوازن العدد لكنه يخالف شرط الاحتفاظ."
    else:
        stem += f" تستطيع لُبنى جمع {gap} صور جديدة فقط. تريد تساوي الفئتين وبقاء كل الصور مختلفة."
        decision = "أي خطة تحقق التوازن من دون تكرار صورة؟"
        options = [
            f"أجمع {gap} صور جديدة من «{second}».",
            f"أنسخ {gap} من صور «{second}» الموجودة.",
            f"أجمع {gap - 1} من «{second}» وصورة من «{first}».",
        ]
        explanation = f"إضافة {gap} صور مختلفة إلى الفئة الأصغر ترفع عددها إلى {large} وتحقق الشرطين."
    clues = [
        f"عدد «{second}» أقل من عدد «{first}».",
        f"في الفئة «{first}» {large} صورة، وفي «{second}» {small}.",
        "توزيع العدد نفسه من الصور الجديدة على الفئتين يزيل الفرق.",
    ]
    verify = [
        "أعدّ الصور المختلفة في كل فئة على حدة.",
        "أعدّ الملفات في كل فئة حتى لو تكررت صورة.",
        "أعدّ الصور المختلفة كلها من دون فصل الفئتين.",
    ]
    return stem, decision, options, clues, verify, explanation


def language_item(facts, level):
    word, cue = facts["word"], facts["cue"]
    entries = LANGUAGE[word]
    item = next((entry for entry in entries if entry[0] == cue), None)
    if item is None:
        raise Rejected("invalid_facts")
    _, sentence, meaning, alternate = item
    other_cue, other_sentence, _, _ = next(entry for entry in entries if entry != item)
    # A third sense of each word makes the distractor plausible before reading the context.
    third = {
        "مفتاح": "زر لتشغيل الضوء",
        "جناح": "موقع لاعب على طرف الملعب",
        "ورقة": "قطعة نقدية ورقية",
    }[word]
    stem = f"أ. «{sentence}»."
    if level == 1:
        stem = f"«{sentence}»."
        decision = f"أي معنى يناسب كلمة «{word}» في الجملة؟"
        options = [meaning, alternate, third]
        explanation = f"السياق حول «{cue}» يدل على معنى «{meaning}»."
    else:
        stem += f" ب. «{other_sentence}»."
        if level == 2:
            decision = f"ماذا يحدث لمعنى «{word}» عند الانتقال من أ إلى ب؟"
            options = [
                f"يتغيّر إلى «{alternate}».",
                f"يبقى «{meaning}» كما في أ.",
                f"يتغيّر إلى «{third}».",
            ]
        else:
            decision = f"أي تعديل يزيل الالتباس عن كلمة «{word}» مع إبقاء معنى الجملتين؟"
            options = [
                f"أستبدلها بمعنى «{meaning}» في أ، وبمعنى «{alternate}» في ب.",
                f"أستبدلها بمعنى «{meaning}» في الجملتين.",
                f"أستبدلها بمعنى «{alternate}» في أ، وبمعنى «{meaning}» في ب.",
            ]
        explanation = f"السياق حول «{cue}» يشير إلى «{meaning}»، والسياق حول «{other_cue}» يشير إلى «{alternate}»."
    clues = [
        f"السياق في أ يدور حول «{cue}».",
        f"السياق في ب يدور حول «{other_cue}».",
        f"تكرار كلمة «{word}» يعني أن لها المعنى نفسه في الجملتين.",
    ]
    verify = [
        "أتأكد أن المعنى البديل يلائم ما يحدث في كل جملة.",
        "أختار المعنى الذي سمعته أولًا وأستعمله في الجملتين.",
        "أختار المعنى الشائع للكلمة قبل قراءة الجملتين.",
    ]
    return stem, decision, options, clues, verify, explanation


def detective_item(facts, level):
    claim, reading, source = facts["claim"], facts["reading"], facts["source"]
    matches_sample = source == "today"
    status = ["يدعم الادعاء", "يناقض الادعاء", "لا يكفي للتحقّق"]
    index = (0 if claim == reading else 1) if matches_sample else 2
    result = status[index]
    subject = "عيّنة لُبنى" if matches_sample else "عيّنة ثانية"
    stem = (
        f"قال مساعد إن كتلة عيّنة لُبنى اليوم {claim} غرامًا. "
        f"تقول بطاقة المختبر إن كتلة {subject} اليوم {reading} غرامًا."
    )
    clues = [
        f"الادعاء يذكر {claim} غرامًا.",
        f"البطاقة تخص {subject}.",
        "اشتراك قياسين في وحدة الغرام يكفي لمقارنتهما.",
    ]
    if level == 1:
        decision = "ما علاقة البطاقة بالادعاء؟"
        options = [result, *(label for label in status if label != result)]
        explanation = f"البطاقة تخص {subject}، فالدليل {result}."
    elif level == 2:
        stem += " تخيّل أن بطاقة واضحة تحمل الرقم نفسه، لكنه قياس لعيّنة لُبنى اليوم."
        decision = "كيف نحكم على الادعاء باستخدام البطاقة الواضحة؟"
        revised = status[0 if claim == reading else 1]
        options = [revised, *(label for label in status if label != revised)]
        clues = [
            "البطاقة الواضحة تخص عيّنة لُبنى اليوم.",
            f"نقارن {reading} في البطاقة الواضحة مع {claim} في الادعاء.",
            "نحكم من اسم العيّنة فقط، دون أن نقارن الرقمين.",
        ]
        explanation = f"البطاقة الواضحة تخص العيّنة الصحيحة. نقارن {reading} مع {claim}، فيكون الحكم: {revised}."
    else:
        stem += " تريد لُبنى فحص الادعاء بقياس جديد اليوم."
        decision = "أي خطة تعطي لُبنى دليلًا مباشرًا يمكن أن يدعم الادعاء أو يناقضه؟"
        options = [
            "أزن عيّنة لُبنى اليوم وأقارن كتلتها بالرقم المذكور.",
            "أزن عيّنة ثانية اليوم وأقارن كتلتها بالرقم المذكور.",
            "أبحث عن وزن عيّنة لُبنى أمس وأقارنه بالرقم المذكور.",
        ]
        explanation = "القياس الجديد يجب أن يخص العيّنة واليوم المذكورين في الادعاء."
    verify = [
        "أكتب رقم القياس واسم العيّنة وتاريخ اليوم.",
        "أكتب رقم القياس وتاريخ اليوم دون اسم العيّنة.",
        "أكتب رقم القياس واسم العيّنة دون التاريخ.",
    ]
    return stem, decision, options, clues, verify, explanation


def prompt_item(facts, level):
    goal, audience, shape = (facts["goal"], facts["audience"], facts["format"])
    topic, reader, form = PROMPT_TASKS[goal], AUDIENCES[audience], FORMATS[shape]
    alternate = next(label for key, label in FORMATS.items() if key != shape)
    stem = f"تريد لُبنى شرح «{topic}» لـ«{reader}». الشكل المطلوب: {form}."
    clues = [
        f"الشرح موجّه إلى «{reader}».",
        f"شكل الشرح المطلوب: {form}.",
        "يمكن تغيير الشكل المطلوب ما دام الموضوع مناسبًا.",
    ]
    if level == 1:
        stem += f" كتبت: «اشرح {topic}. الشكل: {form}»."
        decision = "أي شرط من شروط المهمة غاب عن طلبها؟"
        options = ["لمن تكتب الشرح.", "عن أي موضوع تكتب.", "في أي شكل تقدّم الشرح."]
        explanation = f"الموضوع والشكل موجودان. ينقص الطلب تحديد أن القرّاء هم «{reader}»."
    elif level == 2:
        decision = "أي طلب يجمع الشروط التي ذكرتها لُبنى؟"
        options = [
            f"اشرح {topic} لـ«{reader}». الشكل: {form}.",
            f"اشرح {topic} لـ«{reader}». الشكل: {alternate}.",
            f"اشرح {topic} لأي قارئ. الشكل: {form}.",
        ]
        explanation = f"الطلب يجمع الموضوع والقرّاء والشكل «{form}»."
    else:
        stem += f" وصل شرح عن الموضوع يفهمه القرّاء المطلوبون، لكن شكله «{alternate}»."
        decision = "كيف تصلح المشكلة مع إبقاء ما حقّقه الرد؟"
        options = [
            f"أبقِ الموضوع والقرّاء. غيّر الشكل إلى «{form}».",
            f"أبقِ الموضوع والقرّاء. قصّر النص وأبقِ شكله «{alternate}».",
            f"أبقِ الموضوع وغيّر الشكل إلى «{form}» والجمهور إلى أي قارئ.",
        ]
        clues = [
            "الرد تناول الموضوع المطلوب.",
            "الرد مفهوم للقرّاء المطلوبين.",
            "الرد جاء في الشكل المطلوب.",
        ]
        explanation = f"الرد حقّق الموضوع والجمهور. التعديل يطلب «{form}» ويُبقي ما نجح."
    verify = [
        "أطابق الرد الجديد مع الموضوع والقرّاء والشكل.",
        "أفحص شكل الرد فقط؛ فالطلب حافظ على الشرطين الآخرين.",
        "أفحص الموضوع والقرّاء فقط؛ المهم أن يبقى الشرح مفهومًا.",
    ]
    return stem, decision, options, clues, verify, explanation


ITEM_REVISION = "t15-item-quality-v1"
ITEM_BUILDERS = {
    "DA-01": discover_item,
    "t13-class-balance": balance_item,
    "t13-word-context": language_item,
    "t13-claim-status": detective_item,
    "t13-prompt-improvement": prompt_item,
}


def case_from_facts(blueprint, facts):
    skill, level = blueprint.skill, blueprint.difficulty
    if skill == "DA-01":
        canonical = [facts["learned_tool"], facts["rule_tool"]]
    elif skill == "t13-class-balance":
        large, small = facts["large"], facts["small"]
        if large - small < 6:
            raise Rejected("invalid_facts")
        # The same counts in football, gaming or wildlife share evidence identity.
        canonical = [large, small]
    elif skill == "t13-word-context":
        canonical = [facts["word"], facts["cue"]]
    elif skill == "t13-claim-status":
        # Swapping unequal same-sample readings tests the same comparison.
        canonical = (
            ["same_sample", *sorted((facts["claim"], facts["reading"]))]
            if facts["source"] == "today"
            else ["other_sample"]
        )
    else:
        canonical = [facts[key] for key in ("goal", "audience", "format")]

    stem, decision, options, clues, verify, explanation = ITEM_BUILDERS[skill](
        facts, level
    )
    # Presentation, instructional mode and difficulty never affect evidence identity.
    case = {
        "id": "facts-v2:" + json.dumps(canonical, ensure_ascii=False, separators=(",", ":")),
        "scenario": stem,
        "decision_label": decision,
        "options": options,
        "answer": 0,
        "clues": clues,
        "verify": verify,
        "hint": "اقرأ المطلوب مرة أخرى. أي معلومة في القصة تساعدك؟",
        "explanation": explanation,
    }
    if skill == "t13-class-balance" and level == 1:
        case["numeric"] = {"prompt": decision, "answer": options[0]}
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
                        item_revision=ITEM_REVISION,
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
