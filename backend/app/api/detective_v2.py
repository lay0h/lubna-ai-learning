"""Draft T11 V2 stations, server grading, and unscored closing message."""

import json
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import activity_events, principal, scoped
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.services.access_errors import AccessError
from app.services.world_progression import record_station_completion, require_world_access

VERSION = "t11-v2-proposal.1"
WORLD = "ai_detective"
ACTIVITY = "t11-v2-investigation"
EVIDENCE_EVENT = "evidence-reveal"
PROGRESSION_EVENT = "scene-advance"
ANSWER_EVENT = "independent-assessment"
ROOT = Path(__file__).resolve().parents[3]
PACK = ROOT / "curriculum/drafts/t11-world4/LABNA_T11_World4_Pack"
MAPPING_PATH = ROOT / "curriculum/drafts/t11-world4/mapping.v2.json"
ROUTE = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/detective/v2",
    tags=["T11 AI Detective V2"],
)

OPTIONS = {
    "science": [
        {"id": "supported", "label": "أصدّق"},
        {"id": "incorrect", "label": "أكذّب المعلومة"},
        {"id": "unsupported", "label": "أحتاج دليل أكثر"},
    ],
    "visual": [
        {"id": "supported", "label": "أصدّق"},
        {"id": "incorrect", "label": "أكذّب المعلومة"},
    ],
    "numbers": [
        {"id": "supported", "label": "أصدّق"},
        {"id": "incorrect", "label": "أكذّب المعلومة"},
    ],
}
PREPARED_LABEL = "مثال تعليمي معدّ مسبقًا"


@lru_cache
def content() -> dict:
    data = json.loads((PACK / "content.v2.json").read_text(encoding="utf-8"))
    mapping = json.loads(MAPPING_PATH.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios", [])
    ids = [scenario.get("id") for scenario in scenarios]
    by_stage = {
        station["id"]: [scenario for scenario in scenarios if scenario.get("world") == station["id"]]
        for station in data.get("worlds", [])
    }
    expected = {station["stage"] for station in mapping["stations"]}
    if (
        data.get("version") != VERSION
        or data.get("world") != WORLD
        or len(scenarios) != 18
        or len(set(ids)) != 18
        or set(by_stage) != expected
        or any(len(by_stage[stage]) != 6 for stage in expected)
        or set(by_stage) != set(OPTIONS)
    ):
        raise AccessError(503, "CONTENT_UNAVAILABLE", "The Detective activity could not be verified.")
    return {**data, "mapping": mapping, "byStage": by_stage}


def lesson_id(stage: str) -> str:
    station = next((entry for entry in content()["mapping"]["stations"] if entry["stage"] == stage), None)
    if station is None:
        raise AccessError(404, "LESSON_UNAVAILABLE", "This investigation is unavailable.")
    return station["lessonId"]


def _row(db, student, key: str, *, lock: bool = False):
    query = select(LessonProgress).where(*scoped(student), LessonProgress.lesson == key)
    return db.scalar(query.with_for_update() if lock else query)


def _events(db, row):
    return [entry for entry in activity_events(db, ActivityAttempt, row) if entry.activity == ACTIVITY]


def _answers(events, item_id: str):
    return [event for event in events if event.item == item_id and event.response.get("eventType") == ANSWER_EVENT]


def _index(row) -> int:
    if row.completed or row.scene == "complete":
        return 6
    try:
        return int(row.scene.removeprefix("case-"))
    except (ValueError, AttributeError):
        raise AccessError(409, "CONTENT_VERSION_MISMATCH", "Reload this investigation.") from None


def _new_progress(db, student, stage: str):
    member = student.membership
    db.execute(
        insert(LessonProgress)
        .values(
            school_id=member.school_id,
            classroom_id=member.classroom_id,
            membership_id=member.id,
            lesson=lesson_id(stage),
            release=VERSION,
            scene="case-0",
            revision=1,
            completed=False,
        )
        .on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"])
    )
    row = _row(db, student, lesson_id(stage), lock=True)
    if row is None:
        raise AccessError(503, "CONNECTION_ERROR", "The investigation could not be opened.")
    return row


def _station(stage: str) -> dict:
    return next(entry for entry in content()["worlds"] if entry["id"] == stage)


def roadmap(world: dict, rows: dict, *, full_preview: bool = False) -> dict:
    data = content()
    nodes = []
    station_config = {entry["stage"]: entry for entry in data["mapping"]["stations"]}
    all_complete = full_preview or all(
        rows.get(station_config[stage]["lessonId"]) is not None
        and rows[station_config[stage]["lessonId"]].completed
        for stage in station_config
    )
    secret_row = rows.get(data["mapping"]["secretLessonId"])
    for index, station in enumerate(data["worlds"], 1):
        stage = station["id"]
        row = rows.get(station_config[stage]["lessonId"])
        state = "completed" if row and row.completed else "current" if row else "available"
        nodes.append({
            "id": station_config[stage]["lessonId"],
            "stage": stage,
            "title": station["title"],
            "summary": station["subtitle"],
            "alias": f"T11-V2-0{index}",
            "state": state,
            "playable": True,
            "reason": None,
            "release": VERSION,
            "presentation": "detective-v2",
        })
    nodes.append({
        "id": data["mapping"]["secretLessonId"],
        "stage": "secret",
        "title": "السر الأخير",
        "summary": "رسالة قصيرة من لَبِنة بعد اكتمال التحقيقات الثلاثة.",
        "alias": "T11-V2-04",
        "state": "completed" if secret_row and secret_row.completed else "available" if all_complete else "locked",
        "playable": bool(all_complete),
        "reason": None if all_complete else "PREREQUISITES_REQUIRED",
        "release": VERSION,
        "presentation": "detective-v2",
    })
    return {**world, "title": data["title"], "lessons": nodes}


def _public(progress, db, student, stage: str) -> dict:
    station = _station(stage)
    scenarios = content()["byStage"][stage]
    events = _events(db, progress)
    index = _index(progress)
    answer_events = [entry for entry in events if entry.response.get("eventType") == ANSWER_EVENT]
    first_attempts = {}
    resolved = set()
    for event in answer_events:
        first_attempts.setdefault(event.item, event)
        if event.correct is True:
            resolved.add(event.item)
    result = {
        "experience": "detective-v2",
        "curriculumVersion": VERSION,
        "worldId": WORLD,
        "stage": stage,
        "lessonId": progress.lesson,
        "activityId": ACTIVITY,
        "title": station["title"],
        "subtitle": station["subtitle"],
        "revision": progress.revision,
        "index": index,
        "total": len(scenarios),
        "complete": bool(progress.completed),
        "mastery": None,
        "resolved": len(resolved),
        "firstTryCorrect": sum(event.correct is True for event in first_attempts.values()),
        "exampleLabel": PREPARED_LABEL,
        "current": None,
        "revealed": False,
        "solved": False,
        "feedback": None,
    }
    if index >= len(scenarios):
        return result

    scenario = scenarios[index]
    item_events = [entry for entry in events if entry.item == scenario["id"]]
    revealed = any(entry.response.get("eventType") == EVIDENCE_EVENT for entry in item_events)
    answers = _answers(events, scenario["id"])
    solved = any(entry.correct is True for entry in answers)
    current = {
        "id": scenario["id"],
        "claim": scenario["claim"],
        "mode": scenario["mode"],
    }
    if revealed:
        current.update({
            "alt": scenario["alt"],
            "assetId": scenario["id"] if scenario["asset"] else None,
            "evidence": scenario["evidence"],
            "tool": scenario["tool"],
            "options": OPTIONS[stage],
        })
    result.update(current=current, revealed=revealed, solved=solved)
    if answers:
        result["feedback"] = {
            "kind": "correct" if solved else "retry",
            "message": scenario["feedback"] if solved else {
                "science": "إذا سمعت معلومة عن الطبيعة، دوّر على دليل يشرح السبب أو يبيّن الاستثناء.",
                "visual": "شوف تفاصيل الصورة قبل ما تحكم. بعض الأشياء تتشابه، بس التفاصيل تفرق.",
                "numbers": "قارن الأرقام بنفس الوحدة، وانتبه لأي رقم يدل على المعلومة.",
            }[stage],
        }
    result["attemptsForCurrent"] = len(answers)
    return result


class StationCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "reveal", "answer", "next"]
    value: Annotated[str, Field(min_length=1, max_length=32)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def value_matches_command(self):
        if (self.value is not None) != (self.command == "answer"):
            raise ValueError("Choose one of the active investigation's verdicts.")
        return self


class SecretCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["resume", "open"]


def _require_event(data: StationCommand):
    if data.event is None or data.revision is None:
        raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Reload the investigation and try again.")


def _record(db, row, data, *, event_type, answer=None, correct=None, stage, scenario):
    now = datetime.now(UTC)
    events = _events(db, row)
    attempt_number = 1 + len(_answers(events, scenario["id"]))
    first_answer_at = next((event.created_at for event in events
                            if event.item == scenario["id"]
                            and event.response.get("eventType") == EVIDENCE_EVENT), row.updated_at)
    duration = max(0, int((now - first_answer_at).total_seconds() * 1000))
    mapping = next(entry for entry in content()["mapping"]["stations"] if entry["stage"] == stage)
    response = {
        "schemaVersion": 1,
        "eventRequest": {"command": data.command, "value": data.value, "revision": data.revision},
        "curriculumVersion": VERSION,
        "worldId": WORLD,
        "lessonId": row.lesson,
        "activityId": ACTIVITY,
        "objectiveIds": mapping["objectiveIds"],
        "itemId": scenario["id"],
        "eventType": event_type,
        "activityType": ANSWER_EVENT if event_type == ANSWER_EVENT else "teaching",
        "independent": event_type == ANSWER_EVENT and attempt_number == 1,
        "assistance": ["prior_practice_feedback"] if event_type == ANSWER_EVENT and attempt_number > 1 else [],
        "hintCount": 0,
        "attemptNumber": attempt_number if event_type == ANSWER_EVENT else None,
        "firstAttempt": attempt_number == 1 if event_type == ANSWER_EVENT else None,
        "responseDurationMs": duration if event_type == ANSWER_EVENT else None,
        "recordedAt": now.isoformat(),
    }
    if event_type == ANSWER_EVENT:
        response["answer"] = answer
        if correct is True and scenario.get("source"):
            response["evidenceSource"] = scenario["source"]
    db.add(ActivityAttempt(
        school_id=row.school_id,
        progress_id=row.id,
        event_id=data.event,
        activity=ACTIVITY,
        item=scenario["id"],
        response=response,
        correct=correct,
        created_at=now,
    ))
    row.revision += 1
    row.updated_at = now


@ROUTE.post("/stations/{stage}")
def station(stage: str, data: StationCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    if stage not in OPTIONS:
        raise AccessError(404, "LESSON_UNAVAILABLE", "This investigation is unavailable.")
    key = lesson_id(stage)
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        row = _row(db, student, key, lock=data.command not in {"start", "resume"})
        if data.command == "start":
            if row is None:
                row = _new_progress(db, student, stage)
            elif row.release != VERSION:
                raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This investigation is pinned to another version.")
            return _public(row, db, student, stage)
        if row is None or row.release != VERSION:
            if data.command == "resume":
                raise AccessError(404, "PROGRESS_NOT_FOUND", "No saved investigation was found.")
            row = _new_progress(db, student, stage)
        if row.release != VERSION:
            raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This investigation is pinned to another version.")
        if data.command == "resume":
            return _public(row, db, student, stage)

        _require_event(data)
        prior = db.get(ActivityAttempt, (row.id, data.event))
        if prior is not None:
            expected = {"command": data.command, "value": data.value, "revision": data.revision}
            if prior.response.get("eventRequest") != expected:
                raise AccessError(409, "EVENT_CONFLICT", "This event was already used.")
            return _public(row, db, student, stage)
        if row.revision != data.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the saved investigation.")
        if db.get(ActivityHint, (row.id, data.event)) is not None:
            raise AccessError(409, "EVENT_CONFLICT", "This event was already used.")
        index = _index(row)
        if index >= 6:
            raise AccessError(409, "INVALID_TRANSITION", "This investigation is already complete.")
        scenario = content()["byStage"][stage][index]
        events = _events(db, row)
        revealed = any(event.item == scenario["id"] and event.response.get("eventType") == EVIDENCE_EVENT
                       for event in events)
        answers = _answers(events, scenario["id"])
        solved = any(event.correct is True for event in answers)
        if data.command == "reveal":
            if revealed:
                raise AccessError(409, "INVALID_TRANSITION", "The evidence is already visible.")
            _record(db, row, data, event_type=EVIDENCE_EVENT, stage=stage, scenario=scenario)
        elif data.command == "answer":
            if not revealed or solved:
                raise AccessError(409, "INVALID_TRANSITION", "Open the evidence before choosing a verdict.")
            if data.value not in {option["id"] for option in OPTIONS[stage]}:
                raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose a verdict shown for this station.")
            correct = data.value == scenario["verdict"]
            _record(db, row, data, event_type=ANSWER_EVENT, answer=data.value, correct=correct,
                    stage=stage, scenario=scenario)
        elif data.command == "next":
            if not answers:
                raise AccessError(409, "INVALID_TRANSITION", "Finish checking this claim first.")
            _record(db, row, data, event_type=PROGRESSION_EVENT, stage=stage, scenario=scenario)
            next_index = index + 1
            row.scene = "complete" if next_index >= 6 else f"case-{next_index}"
            row.completed = next_index >= 6
        return _public(row, db, student, stage)


@ROUTE.post("/secret")
def secret(data: SecretCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        mapping = content()["mapping"]
        all_complete = all(
            (row := _row(db, student, station["lessonId"])) is not None and row.completed
            for station in mapping["stations"]
        )
        all_complete = all_complete or bool(db.info.get("full_journey_preview"))
        if not all_complete:
            raise AccessError(403, "PREREQUISITES_REQUIRED", "Complete the three investigations first.")
        row = _row(db, student, mapping["secretLessonId"], lock=data.command == "open")
        if data.command == "open" and row is None:
            member = student.membership
            db.execute(
                insert(LessonProgress)
                .values(
                    school_id=member.school_id,
                    classroom_id=member.classroom_id,
                    membership_id=member.id,
                    lesson=mapping["secretLessonId"],
                    release=VERSION,
                    scene="opened",
                    revision=1,
                    completed=True,
                )
                .on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"])
            )
            row = _row(db, student, mapping["secretLessonId"], lock=True)
            record_station_completion(db, student, mapping["secretLessonId"])
        elif row is not None and row.release != VERSION:
            raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This message is pinned to another version.")
        opened = bool(row and row.completed)
        return {
            "experience": "detective-v2-secret",
            "curriculumVersion": VERSION,
            "unlocked": all_complete,
            "opened": opened,
            "title": "الذكاء الحقيقي يبدأ منك" if opened else "عندي سرّ ودي أقوله لك!",
            "intro": "هذي رسالة خاصة لك، بعد كل التحقيقات اللي أنجزتها." if not opened else None,
            "messages": content()["closing"] if opened else [],
            "mastery": None,
            "scored": False,
        }


@ROUTE.get("/stations/{stage}/result")
def result(stage: str, school_slug: SchoolSlug, token: SessionToken, db: Database):
    if stage not in OPTIONS:
        raise AccessError(404, "LESSON_UNAVAILABLE", "This investigation is unavailable.")
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        row = _row(db, student, lesson_id(stage))
        if row is None or row.release != VERSION:
            raise AccessError(404, "PROGRESS_NOT_FOUND", "No saved investigation was found.")
        mapping = next(entry for entry in content()["mapping"]["stations"] if entry["stage"] == stage)
        attempts = [event for event in _events(db, row) if event.response.get("eventType") == ANSWER_EVENT]
        return {
            "schemaVersion": 1,
            "curriculumVersion": VERSION,
            "worldId": WORLD,
            "lessonId": row.lesson,
            "activityId": ACTIVITY,
            "objectiveIds": mapping["objectiveIds"],
            "evidenceKind": "activity",
            "activityCompleted": row.completed,
            "lessonCompleted": row.completed,
            "mastery": None,
            "updatedAt": row.updated_at,
            "attempts": [
                {"id": event.event_id, "itemId": event.item, "response": event.response["answer"],
                 "correct": event.correct, "recordedAt": event.created_at}
                for event in attempts
            ],
            "hints": [],
        }
