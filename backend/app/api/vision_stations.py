"""Draft Visual Intelligence stations composed on the existing T03 lesson contract."""

import json
from functools import lru_cache
from pathlib import Path

from sqlalchemy import select

from app.database.cv_comparisons import CVRunComparison
from app.database.cv_training import CVTrainingRun, bind_cv_membership
from app.services.access_errors import AccessError

VERSION = "1.2.0"
BANK = (
    Path(__file__).resolve().parents[3]
    / "curriculum/grade-4/vision-stations-1.2.0.private.json"
)
STATIONS = {
    "vi-train-model": {
        "title": "درّب نموذجك",
        "objective": "وش يتعلّم البرنامج من الصور اللي نختارها؟",
        "intro": "اليوم أنت المدرّب! البرنامج يتعلّم يفرّق بين الأشياء من الصور اللي تختارها. خلّنا نشوف وش يصير لما يجرّب صور جديدة.",
        "activityDialogue": "اختر مجموعة، وبعدها خذ عشر صور مختلفة من كل نوع.",
        "cta": "يلا نختار الصور!",
        "closing": "صور الاختبار جديدة على البرنامج. أخطاؤه فيها تساعدنا نعرف وين نقدر نحسّن اختياراتنا.",
        "lab": "training",
    },
    "why-ai-makes-mistakes": {
        "title": "حقق في الخطأ",
        "objective": "كيف يؤثر عدد أمثلة كل نوع على أداء البرنامج؟",
        "intro": "إذا شاف البرنامج أمثلة كثيرة من نوع وأمثلة قليلة من نوع ثاني، وش تتوقع يصير؟ خلّنا نغيّر الأعداد ونجرّب بنفس صور الاختبار.",
        "activityDialogue": "ابدأ بتدريب متساوٍ، وبعدها غيّر عدد الصور. خلّ الاختبار نفسه عشان تعرف وش اللي تغيّر.",
        "cta": "يلا نقارن!",
        "closing": "الحين شفت نتائج تجربتك. عدد الصور ونوعها ممكن يغيّر النتيجة، والاختبار يساعدنا نشوف أثر التغيير.",
        "lab": "comparison",
    },
    "vi-vision-mission": {
        "title": "مهمة مستكشف الرؤية",
        "objective": "استعمل اللي عرفته عن الألوان والصور وأخطاء البرنامج.",
        "intro": "يا مستكشف، حان وقت تجرب اللي تعلّمته! بنشوف كيف تظهر الألوان، ونراجع صور التدريب وأخطاء البرنامج.",
        "cta": "ابدأ المهمة!",
        "closing": "خلّصت مهمة الرؤية! صرت تعرف كيف تسأل عن الصور اللي تعلّم منها البرنامج، وكيف تختبره على صور جديدة.",
        "lab": "mission",
    },
}


def enabled(settings, key):
    if not (settings.full_journey_preview or settings.team_testing or settings.hosted_team_testing):
        return False
    return (
        settings.vision_mission_preview
        if key == "vi-vision-mission"
        else settings.cv_internal_preview_enabled
    )


@lru_cache
def definitions():
    bank = json.loads(BANK.read_text(encoding="utf-8"))["lessons"]
    return {
        key: {
            **station,
            "id": key,
            "adapter": "vision-station",
            "activity": key,
            "objectiveId": bank[key][0]["objectiveId"],
            "instructions": station["objective"],
            "note": "",
            "scenes": [
                {"id": "intro", "dialogue": station["intro"]},
                *(
                    []
                    if station["lab"] == "mission"
                    else [
                        {"id": "experiment", "dialogue": station["activityDialogue"]},
                    ]
                ),
                {"id": "challenge", "activity": key},
            ],
            "items": [{**item, "scene": "challenge"} for item in bank[key]],
        }
        for key, station in STATIONS.items()
    }


def require_experiment(db, student, lesson, run_id, comparison_id):
    member = student.membership
    bind_cv_membership(db, member.id)
    if lesson == "vi-train-model" and run_id and comparison_id is None:
        run = db.scalar(
            select(CVTrainingRun).where(
                CVTrainingRun.id == run_id,
                CVTrainingRun.status == "completed",
                CVTrainingRun.selection_mode == "balanced",
                CVTrainingRun.school_id == member.school_id,
                CVTrainingRun.classroom_id == member.classroom_id,
                CVTrainingRun.membership_id == member.id,
            )
        )
        if run and run.result and run.result.get("test_evaluated") is True:
            return {"cvRunId": str(run.id)}
    if lesson == "why-ai-makes-mistakes" and comparison_id and run_id is None:
        comparison = db.scalar(
            select(CVRunComparison).where(
                CVRunComparison.id == comparison_id,
                CVRunComparison.change_type == "class_balance",
                CVRunComparison.school_id == member.school_id,
                CVRunComparison.classroom_id == member.classroom_id,
                CVRunComparison.membership_id == member.id,
            )
        )
        if comparison and comparison.comparison.get("comparable") is True:
            first, second = (
                db.get(CVTrainingRun, run_id)
                for run_id in (comparison.v1_run_id, comparison.v2_run_id)
            )
            if (
                first
                and second
                and first.selection_mode == "balanced"
                and second.selection_mode == "class_balance_experiment"
            ):
                return {"cvComparisonId": str(comparison.id)}
    raise AccessError(
        409, "CV_EXPERIMENT_REQUIRED", "Finish the training experiment first."
    )
