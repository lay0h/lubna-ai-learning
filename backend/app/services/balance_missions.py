"""Authored visual class-balance missions adapted from the local pilot."""

from dataclasses import dataclass

from app.services.micro_challenges import fingerprint

SKILL_ID = "t13-class-balance"
LAB_ID = "visual_intelligence"
BANK_VERSION = "t15-visual-class-balance-1"
TEMPLATE_ID = "t15:visual_intelligence:visual-class-balance"


@dataclass(frozen=True)
class Scene:
    id: str
    level: int
    title: str
    story: str
    rows: tuple[tuple[str, int, str], tuple[str, int, str]]
    test_choices: tuple[str, str, str] | None = None


BANK = (
    Scene("shape-studio", 1, "مختبر الأشكال", "لَبِنة تجمع صور الأشكال عشان تدرّب البرنامج يفرّق بينها.",
          (("الدوائر", 10, "circle"), ("المثلثات", 4, "triangle"))),
    Scene("night-observatory", 1, "مرصد الليل", "صورنا السماء وصنّفنا الصور قبل التدريب.",
          (("القمر", 3, "moon"), ("النجوم", 8, "star"))),
    Scene("school-garden", 1, "حديقة المدرسة", "هذي الصور اللي جهزناها لبرنامج يميّز بين الأوراق والأزهار.",
          (("الأوراق", 9, "leaf"), ("الأزهار", 5, "flower"))),
    Scene("ocean-camera", 1, "كاميرا تحت البحر", "لَبِنة رتّبت صور كاميرا البحر في مجموعتين.",
          (("السلاحف", 2, "turtle"), ("الأسماك", 7, "fish"))),
    Scene("recycling-sorter", 1, "محطة التدوير", "ندرب برنامج يميّز بين العلب والقوارير قبل ما يفرزها.",
          (("العلب", 11, "can"), ("القوارير", 6, "bottle"))),
    Scene("transit-gallery", 1, "صور المواصلات", "لَبِنة عدّت صور المركبات قبل ما تبدأ التدريب.",
          (("القطارات", 4, "train"), ("الحافلات", 9, "bus"))),
    Scene("museum-lights", 2, "ورشة المتحف", "نبي نكمّل مجموعة التدريب قبل ما نجرّب برنامج المتحف.",
          (("المصابيح", 12, "lamp"), ("الساعات", 5, "clock"))),
    Scene("weather-board", 2, "لوحة الطقس", "تقدر لَبِنة تلتقط صور جديدة للغيوم أو للشمس. ما تحتاج تحذف أي صورة.",
          (("الغيوم", 5, "cloud"), ("الشمس", 11, "sun"))),
    Scene("library-scanner", 2, "ماسح المكتبة", "تبغى لَبِنة تساوي العدد بين صور الكتب ودفاتر الملاحظات.",
          (("الكتب", 13, "book"), ("الدفاتر", 7, "note"))),
    Scene("building-survey", 2, "جولة في المدرسة", "صور الشبابيك أكثر من الأبواب. خلّ التدريب فيه عدد متساوي منها.",
          (("الأبواب", 6, "door"), ("الشبابيك", 12, "window"))),
    Scene("workshop-locker", 2, "خزانة الورشة", "قبل ما يبدأ التدريب، عند لَبِنة فرصة تصوّر معدات زيادة.",
          (("الخوذ", 14, "helmet"), ("القفازات", 9, "glove"))),
    Scene("reef-survey", 2, "رحلة للشعاب", "صور التدريب جاهزة. بقى نضيف صور لين يصير العدد متساوي.",
          (("الأصداف", 7, "shell"), ("المرجان", 15, "coral"))),
    Scene("night-bird-study", 3, "جولة الطيور", "لَبِنة تبي تساوي صور التدريب، وبعدها تختبر كيف يتعرّف البرنامج على الطيور.",
          (("البوم", 5, "owl"), ("العصافير", 16, "bird")), (
              "أخليه يجرّب صور جديدة من النوعين ما شافها وقت التدريب.",
              "أختبره على نفس الصور اللي تدرب عليها.",
              "أختبره بصور عصافير فقط.",
          )),
    Scene("geometry-rematch", 3, "تجربة الأشكال الثانية", "عندنا نسختان من البرنامج. واحدة قبل ما نساوي صور التدريب والثانية بعده.",
          (("المثلثات", 16, "triangle"), ("الدوائر", 9, "circle")), (
              "أختبر النسختين على نفس الصور الجديدة وأقارن أي وحدة تغلط أقل.",
              "أعطي كل نسخة صور مختلفة وأقارن عدد الأخطاء.",
              "أقارن أسماء المجموعتين وأختار الاسم الأقصر.",
          )),
    Scene("underwater-check", 3, "إعادة فحص صور البحر", "البرنامج كان يصيب في الأسماك ويغلط كثير في السلاحف. ودّنا نشوف إذا تغيّر هذا بعد التدريب.",
          (("السلاحف", 8, "turtle"), ("الأسماك", 15, "fish")), (
              "أشوف أخطاء كل مجموعة في صور اختبار ما دخلت في التدريب.",
              "أكتفي بعدّ صور الأسماك اللي عرفها البرنامج.",
              "أحسب كم صورة حفظنا في مجلد التدريب.",
          )),
    Scene("equipment-proof", 3, "اختبار معدات الورشة", "عندنا صور من ورشة ثانية ما شافها البرنامج. نقدر نحتفظ فيها عشان نختبره بعد التدريب.",
          (("الخوذ", 17, "helmet"), ("القفازات", 6, "glove")), (
              "أجرّب صور الورشة الثانية بعد التدريب، لأنها جديدة على البرنامج.",
              "أدرّبه على كل الصور الجديدة وبعدين أختبره عليها.",
              "أشيل صور الاختبار وأعتمد على عدّ صور التدريب.",
          )),
    Scene("recycling-check", 3, "فحص الفرز الذكي", "في الدفعة الجديدة بعض الصور مظلمة. نبغى نتأكد أن البرنامج صار يتعرّف على النوعين أفضل.",
          (("القوارير", 8, "bottle"), ("العلب", 18, "can")), (
              "أختبر النوعين بصور جديدة واضحة ومظلمة، وألاحظ أخطاء كل نوع.",
              "أختبر العلب بصورة واضحة واحدة إذا عرفها أوقف.",
              "أراجع صور التدريب وأتجاهل كل صور الاختبار المظلمة.",
          )),
    Scene("station-proof", 3, "اختبار صور المواصلات", "بعد التدريب، زميلك قال إن البرنامج تحسّن. خلّنا نختبر كلامه.",
          (("الحافلات", 19, "bus"), ("القطارات", 11, "train")), (
              "أستخدم صور جديدة من النوعين وأقارن أخطاءه بالنسخة الأولى.",
              "أعتمد على رأي زميلي بدون تجربة.",
              "أعد الصور مرة ثانية وأعتبر العدد نتيجة الاختبار.",
          )),
)


def _choice(part_id, label, choices, offset, misconception_codes):
    order = [(offset + index) % len(choices) for index in range(len(choices))]
    return {
        "id": part_id,
        "type": "single",
        "label": label,
        "options": [{"id": f"o{index}", "label": choices[original]} for index, original in enumerate(order)],
    }, f"o{order.index(0)}", {
        f"o{index}": misconception_codes[original - 1]
        for index, original in enumerate(order) if original != 0
    }


def select_mission(level, seen, role):
    for scene in BANK:
        if scene.level != level:
            continue
        small, large = sorted(row[1] for row in scene.rows)
        digest = fingerprint(SKILL_ID, {"id": f"visual-counts-{large}-{small}"})
        if digest not in seen:
            return _mission(scene, digest, role)
    return None


def _mission(scene, digest, role):
    (small, small_count, _), (large, large_count, _) = sorted(scene.rows, key=lambda row: row[1])
    offset = int(digest[0], 16) % 3
    gap = large_count - small_count
    if scene.level == 1:
        instructions = "أي مجموعة صورها أقل؟"
        options = (small, large, "العدد متساوي")
        hint = "عدّ الصور في المجموعتين. أي عدد أصغر؟"
        explanation = f"صور {small} أقل. عددها {small_count}، والمجموعة الثانية فيها {large_count}."
    else:
        instructions = "كيف تخلي العدد متساوي بدون ما تحذف صور؟"
        options = (
            f"أضيف {gap} إلى مجموعة {small}.",
            f"أضيف {gap} إلى مجموعة {large}.",
            "أضيف العدد نفسه للمجموعتين.",
        )
        hint = "احسب الفرق بين العددين. زد المجموعة اللي فيها صور أقل."
        explanation = f"إذا أضفت {gap} لمجموعة {small}، يصير في كل مجموعة {large_count} صورة."
    decision_codes = ("larger-group", "equal-groups") if scene.level == 1 else ("larger-group", "equal-addition")
    decision, key, cues = _choice("decision", instructions, options, offset, decision_codes)
    parts = [decision]
    keys = {"decision": key}
    support_keys = {"decision": cues}
    if scene.test_choices is not None:
        verification, key, cues = _choice(
            "verify", "وبعد ما يتدرّب، كيف تتأكد من النتيجة؟", scene.test_choices,
            (offset + 1) % 3, ("verify", "verify"),
        )
        parts.append(verification)
        keys["verify"] = key
        support_keys["verify"] = cues
        explanation += f" وبعدها تقدر تتحقق بالطريقة هذي: {scene.test_choices[0]}"

    return (
        {
            "schema_version": 1, "fingerprint": digest, "lab_id": LAB_ID,
            "skill_id": SKILL_ID, "objective_id": SKILL_ID,
            "template_id": TEMPLATE_ID, "template_version": "1",
            "rubric_id": "t15-objective-parts", "rubric_version": "1",
            "curriculum_version": BANK_VERSION, "difficulty": scene.level, "mode": role,
            "story": scene.story, "instructions": instructions, "parts": parts,
            "theme": None, "illustrative": True, "hint_available": role == "guided",
            "visual": {
                "title": scene.title,
                "rows": [{"label": label, "count": count, "symbol": symbol} for label, count, symbol in scene.rows],
                "caption": "الصور اللي عندنا للتدريب",
            },
        },
        {"answer": keys, "hint": hint, "explanation": explanation, "support_keys": support_keys},
        {"source": "authored", "model": None, "prompt_version": None,
         "validation": "verified-bank", "case_id": scene.id},
    )
