"""Render an Arabic review copy without the protected scoring key."""


def write_review(path, bundle):
    package, teach, knowledge, misconceptions, bank, (formative, mastery) = bundle
    text = [
        "# الذكاء الاصطناعي حولي — مراجعة محتوى التحدي الأول", "",
        f"مسودة تربوية {package['contentVersion']} · الهدف DA-01 · الأعمار ٩–١٢.", "",
        "جميع الأمثلة سيناريوهات تعليمية افتراضية. هذه النسخة للمراجعة الداخلية.", "",
        "## ١. التعلّم قبل التصنيف", "",
        "يتعرّف الطالب على استخدامات مألوفة للذكاء الاصطناعي ويعلل حكمه بآلية محددة.", "",
        "### مقدّمة لَبِنة", "",
        *[f"{paragraph}\n" for paragraph in package["introduction"]],
    ]
    for row in teach:
        text += [
            f"### {row['context']}", "",
            f"- **لَبِنة، {row['aiTitle']}**. {row['aiDialogue']}",
            f"- **لَبِنة، {row['fixedTitle']}**. {row['fixedDialogue']}",
            f"- **العرض البصري**. {row['visual']}",
            f"- **خلاصة لَبِنة**. {row['synthesis']}", "",
        ]
    text += [
        "## ٢. التحقق من الفهم", "",
        *[f"- {label}" for label in package["understandingChoices"].values()], "",
        "يحدد الاختيار مسار الشرح فقط. يجيب الطالب بعده عن سؤال تكويني مستقل. قد يقدم النظام دعمًا ثم سؤالًا جديدًا قبل التدريب.", "",
        "## ٣. مؤشرات الالتباس والدعم", "",
    ]
    for row in misconceptions:
        text += [
            f"### {row['reasoning']} · {row['id']}", "",
            f"- **الأدلة المحتملة**. {row['evidence']}",
            f"- **هدف الدعم**. {row['objective']}",
            f"- **أسلوب التدريس**. {row['strategy']}",
            f"- **إعادة التحقق**. {row['reassessment']}",
            f"- **شرح احتياطي مقترح**. {row['fallback']}",
            f"- **المعرفة المرتبطة**. {', '.join(row['knowledgeIds'])}", "",
        ]
    text += ["## ٤. بنك أمثلة التدريب", "",
             "تتضمن الخطة ثمانية أمثلة فريدة موزعة بالتساوي بين الفئتين. يمكن أن يطابق الاهتمامات أربعة أمثلة على الأكثر.",
             "في البنك ٥٨ مثالًا تمهيديًا، و٢٨ متوسطًا، و١٠ متقدمة. يقيس المستوى مقدار التفكير المطلوب.",
             "يعرض كل مثال وصف الآلية، وتعرض الإجابة وسببها بعد المحاولة وفق قرار الخادم.", ""]
    levels = {1: "تمهيدي", 2: "متوسط", 3: "متقدم"}
    tags_ar = dict(zip(package["interestKeys"], (
        "الرسم والتصميم", "العلوم والتجارب", "الحيوانات والطبيعة", "الفضاء",
        "الروبوتات", "القصص", "الرياضة", "الألغاز",
    ), strict=True))
    for row in bank:
        label = "يستخدم الذكاء الاصطناعي" if row["classification"] == "ai" else "لا يستخدم الذكاء الاصطناعي"
        tags = "، ".join(tags_ar[tag] for tag in row["interestTags"]) or "عام"
        text += [
            f"### {row['title']} · {row['id']}", "", f"**{row['context']}**. {row['scenario']}", "",
            f"- **إجابة المراجعة**. {label}.",
            f"- **المستوى**. {levels[row['difficulty']]} · **الاهتمام**. {tags} · **المفهوم**. {row['conceptIds'][0]}",
            f"- **التلميح**. {row['hint']}",
            f"- **بعد محاولة غير صحيحة**. {row['feedback']['afterIncorrect']}",
            f"- **العرض المقترح**. {row['visual']}", "",
        ]
    text += ["## ٥. المعرفة العلمية", "", "هذا القسم مرجع للمعلم وللمساعد بعد الاعتماد. لا يُعرض كاملًا ضمن مقدمة الدرس.", ""]
    for row in knowledge:
        links = " · ".join(f"[{key}]({package['sources'][key]})" for key in row["sourceIds"])
        text += [
            f"### {row['title']} · {row['id']}", "",
            f"- **التفسير العلمي**. {row['scientific']}",
            f"- **للطلاب**. {row['child']}",
            f"- **حدود المفهوم**. {row['boundary']}",
            f"- **مثال**. {row['example']}",
            f"- **إرشاد للتدريس**. {row['teachingGuidance']}",
            f"- **سؤال متوقع**. {row['studentQuestion']}",
            f"- **مفاهيم والتباسات مرتبطة**. {', '.join(row['related'] + row['misconceptions'])}",
            f"- **المصادر**. {links}", "",
        ]
    modes = {
        "classification": "تصنيف", "reason-selection": "اختيار السبب",
        "paired-comparison": "مقارنة زوجية", "transfer": "نقل الفهم إلى موقف جديد",
    }
    for heading, rows in (("٦. أسئلة التقييم التكويني", formative), ("٧. أسئلة الإتقان المستقلة", mastery)):
        text += [f"## {heading}", ""]
        for row in rows:
            text += [
                f"### {row['id']} · {modes[row['type']]}", "", row["prompt"], "",
                *[f"{option['id']}. {option['label']}" for option in row["options"]], "",
            ]
    text += [
        "اقتراح للمراجعة مع المعلمين ومسؤولي المسارين T02 وT15. ست إجابات صحيحة من ثمانٍ، مع إجابة صحيحة على الأقل في كل من التعرف والفهم والنقل.",
        "التقييم التكويني والثقة المصرح بها لا يؤديان إلى تسجيل الإتقان. يطبق الخادم قواعد التصحيح المعتمدة وإذن المعلم بعد المراجعة.",
    ]
    path.write_text("\n".join(text) + "\n", encoding="utf-8")
