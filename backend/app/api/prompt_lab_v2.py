"""Local, educator-review T12 V2 stations using existing T03 progress tables.

Protected answer material is loaded only by the backend. Free-text prompts are
never accepted by this API; writing stations record only non-text activity events.
"""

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
from app.services.world_progression import require_world_access

VERSION = "t12-v2-proposal.1"
WORLD = "prompt_lab"
ACTIVITY_PREFIX = "prompt-lab."
ROOT = Path(__file__).resolve().parents[3]
PACK = ROOT / "curriculum/drafts/t12-world5/LABNA_T12_World5_Codex_Pack"
ROUTE = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/prompt-lab/v2",
    tags=["T12 Prompt Lab V2 (local draft)"],
)
STAGES = {"different-prompts", "add-context", "create-prompt", "prompt-coach", "refine-compare"}
OBJECTIVES = {
    "different-prompts": ["PL-V2-COMPARE"],
    "add-context": ["PL-V2-CONTEXT"],
    "create-prompt": ["PL-V2-BUILD"],
    "prompt-coach": ["PL-V2-WRITE"],
    "refine-compare": ["PL-V2-REVISE", "PL-V2-VERIFY", "PL-V2-AGENCY"],
}
LOCAL_HINTS = (
    "وش تبي مني أسوي؟",
    "وش موضوع طلبك؟",
    "مين بيقرأ الرد؟",
    "كم فكرة أو جملة تحتاج؟",
)


@lru_cache
def content() -> dict:
    read = lambda name: json.loads((PACK / name).read_text(encoding="utf-8"))
    journey = read("content/journey_copy.draft.json")
    scenarios_doc = read("content/scenarios.draft.json")
    protected = read("server-review/answer_key.protected.json")
    knowledge = read("knowledge/rag_knowledge.draft.json")
    misconceptions = read("knowledge/misconceptions.draft.json")
    objectives = read("objectives.json")
    mappings = read("knowledge/scenario_mapping.review.json")
    scenarios = scenarios_doc.get("items", [])
    keys = protected.get("items", [])
    stations = journey.get("stations", [])
    ids = {entry.get("id") for entry in scenarios}
    if (
        journey.get("content_version") != VERSION
        or journey.get("world") != WORLD
        or journey.get("review_status") != "draft"
        or len(stations) != 5
        or {entry.get("id") for entry in stations} != STAGES
        or len(scenarios) != 14
        or len(ids) != 14
        or {entry.get("item_id") for entry in keys} != ids
        or len(knowledge.get("chunks", [])) != 20
        or len(misconceptions.get("misconceptions", [])) != 14
        or len(objectives.get("objectives", [])) != 7
        or len(mappings.get("mappings", [])) != 14
    ):
        raise AccessError(503, "CONTENT_UNAVAILABLE", "The Prompt Lab content could not be verified.")
    return {
        "journey": journey,
        "scenarios": scenarios,
        "keys": {entry["item_id"]: entry for entry in keys},
        "byStage": {stage["id"]: [item for item in scenarios if item["station_id"] == stage["id"]] for stage in stations},
        "station": {entry["id"]: entry for entry in stations},
        "knowledge": knowledge,
        "misconceptions": misconceptions,
        "objectives": objectives,
        "mappings": mappings,
    }


def _activity(stage: str) -> str:
    return content()["station"][stage]["activity_id"]


def _row(db, student, stage: str, *, lock=False):
    query = select(LessonProgress).where(*scoped(student), LessonProgress.lesson == stage)
    return db.scalar(query.with_for_update() if lock else query)


def _events(db, row, stage: str):
    activity = _activity(stage)
    return [event for event in activity_events(db, ActivityAttempt, row) if event.activity == activity]


def _hints(db, row, stage: str):
    activity = _activity(stage)
    return [event for event in activity_events(db, ActivityHint, row) if event.item.startswith(activity + ":")]


def _index(row, stage):
    if row.completed or row.scene == "complete":
        return len(content()["byStage"][stage])
    try:
        return int(row.scene.removeprefix("item-"))
    except (ValueError, AttributeError):
        raise AccessError(409, "CONTENT_VERSION_MISMATCH", "Reload this station.") from None


def roadmap(world: dict, rows: dict, *, full_preview: bool = False) -> dict:
    journey = content()["journey"]
    from app.api.learning import block_reason

    source_nodes = {node["id"]: node for node in world.get("lessons", [])}
    nodes = []
    for station in journey["stations"]:
        row = rows.get(station["id"])
        reason = block_reason(source_nodes.get(station["id"], {}), rows, full_preview=full_preview)
        state = "locked" if reason else "completed" if row and row.completed else "current" if row else "available"
        nodes.append({
            "id": station["id"],
            "stage": station["id"],
            "title": station["title_ar"],
            "summary": station["intro_ar"],
            "state": state,
            "playable": state in {"available", "current", "completed"},
            "reason": reason,
            "release": VERSION,
            "presentation": "prompt-lab-v2",
        })
    return {**world, "title": journey["title_ar"], "lessons": nodes}


def _public(db, row, stage: str) -> dict:
    pack = content()
    station = pack["station"][stage]
    scenarios = pack["byStage"][stage]
    events = _events(db, row, stage)
    hints = _hints(db, row, stage)
    index = min(_index(row, stage), len(scenarios))
    current = None
    feedback = None
    latest_hint = None
    if index < len(scenarios):
        item = scenarios[index]
        item_events = [event for event in events if event.item == item["id"]]
        keyed = pack["keys"][item["id"]]
        if stage == "different-prompts":
            revealed_ids = [event.response.get("optionId") for event in item_events if event.response.get("eventType") == "reveal"]
            revealed = {option["id"]: option["reply_ar"] for option in item["options"] if option["id"] in revealed_ids}
            current = {"id": item["id"], "goal": item["goal_ar"], "question": item["question_ar"],
                       "options": [{"id": option["id"], "prompt": option["prompt_ar"]} for option in item["options"]],
                       "revealed": revealed, "revealCta": item["reveal_cta_ar"]}
            answers = [event for event in item_events if event.response.get("eventType") == "answer"]
            current["selectedOption"] = answers[-1].response.get("optionId") if answers else None
            current["answered"] = bool(answers)
            current["solved"] = any(event.correct is True for event in answers)
            if answers:
                last = answers[-1]
                feedback = {"kind": "correct" if last.correct else "retry",
                            "message": keyed["feedback_ar"] if last.correct else keyed["retry_hint_ar"]}
        elif stage == "add-context":
            is_revealed = any(event.response.get("eventType") == "reveal" for event in item_events)
            selected_correct = any(event.correct is True and event.response.get("eventType") == "answer" for event in item_events)
            resent = any(event.response.get("eventType") == "resend" for event in item_events)
            current = {"id": item["id"], "goal": item["goal_ar"], "prompt": item["prompt_ar"],
                       "question": item["question_ar"], "options": [{"id": option["id"], "label": option["text_ar"]} for option in item["options"]],
                       "revealed": is_revealed, "beforeReply": item["before_reply_ar"] if is_revealed else None,
                       "improvedPrompt": keyed["improved_prompt_ar"] if selected_correct else None,
                       "afterReply": keyed["after_reply_ar"] if resent else None,
                       "sendLabel": item["send_cta_ar"], "retryLabel": item["retry_cta_ar"], "selectedCorrect": selected_correct}
            answers = [event for event in item_events if event.response.get("eventType") == "answer"]
            current["selectedOption"] = answers[-1].response.get("optionId") if answers else None
            current["answered"] = bool(answers)
            if answers:
                last = answers[-1]
                feedback = {"kind": "correct" if last.correct else "retry",
                            "message": keyed["feedback_ar"] if last.correct else keyed["retry_hint_ar"]}
        elif stage == "create-prompt":
            sends = [event for event in item_events if event.response.get("eventType") == "send"]
            last = sends[-1] if sends else None
            current = {"id": item["id"], "goal": item["goal_ar"],
                       "parts": [{"id": part["id"], "label": part["label_ar"], "options": [{"id": option["id"], "label": option["text_ar"]} for option in part["options"]]} for part in item["parts"]],
                       "joinOrder": item["join_order"], "sendLabel": item["send_cta_ar"],
                       "selection": last.response.get("selections") if last else None,
                       "reply": last.response.get("simulatedReply") if last else None,
                       "lastCorrect": last.correct if last else None,
                       "answered": bool(last),
                       "solved": bool(last and last.correct is True)}
            if last:
                feedback = {"kind": "correct" if last.correct else "retry",
                            "message": keyed["feedback_ar"] if last.correct else keyed["retry_hint_ar"]}
        elif stage == "prompt-coach":
            item_hints = [hint for hint in hints if hint.item == f"{_activity(stage)}:{item['id']}"]
            if item_hints:
                latest_hint = LOCAL_HINTS[item_hints[-1].hint_index]
            practice_events = [event for event in item_events if event.response.get("eventType") == "local-practice-step"]
            current = {"id": item["id"], "goal": item["goal_ar"], "task": item["task_id"],
                       "sendLabel": item["send_cta_ar"], "maxChars": item["max_chars"],
                       "practiceSubmissions": len(practice_events), "hintCount": len(item_hints)}
        else:
            locked = any(event.response.get("eventType") == "independent-text-omitted" for event in item_events)
            justification = next((event.response.get("criteriaIds") for event in reversed(item_events) if event.response.get("eventType") == "justification"), None)
            current = {"id": item["id"], "goal": item["goal_ar"], "prompt": item["before_prompt_ar"],
                       "beforeReply": item["before_reply_ar"], "comparisonQuestion": item["comparison_question_ar"],
                       "afterReply": " ".join(keyed["reply_examples"]["on_topic_fit"][:3]) if locked else None,
                       "sendLabel": item["send_cta_ar"], "maxChars": item["max_chars"],
                       "justificationOptions": [{"id": option["id"], "label": option["text_ar"]} for option in item["justification_options"]] if locked else [],
                       "textSubmitted": locked, "justificationSaved": justification is not None,
                       "gradingStatus": "not-graded-privacy-policy"}
    return {
        "experience": "prompt-lab-v2", "curriculumVersion": VERSION, "reviewStatus": "draft",
        "worldId": WORLD, "stage": stage, "lessonId": station["id"], "activityId": station["activity_id"],
        "title": station["title_ar"], "intro": station["intro_ar"], "closing": station["closing_ar"],
        "entryBubbles": pack["journey"]["entry_bubbles_ar"] if stage == "different-prompts" else [],
        "entryCta": pack["journey"]["entry_cta_ar"] if stage == "different-prompts" else None,
        "closingBubbles": pack["journey"]["closing_bubbles_ar"] if row.completed and stage == "refine-compare" else [],
        "celebration": pack["journey"]["celebration_ar"] if row.completed and stage == "refine-compare" else None,
        "replyLabel": pack["journey"]["reply_label_ar"], "revision": row.revision,
        "index": index, "total": len(scenarios), "complete": bool(row.completed), "mastery": None,
        "evidenceMode": station["mode"], "current": current, "feedback": feedback,
        "hint": latest_hint, "hintCount": current.get("hintCount", 0) if current else 0,
        "rawTextPersisted": False,
    }


class StationCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "reveal", "answer", "resend", "send", "next", "hint", "practice-step", "lock-independent", "justification", "complete"]
    item: Annotated[str, Field(pattern=r"^PL0[1-5]-[a-z-]{1,40}$")] | None = None
    value: Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")] | None = None
    selections: dict[Annotated[str, Field(pattern=r"^[a-z]{1,12}$")], Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,48}$")]] | None = None
    criteria: list[Annotated[str, Field(pattern=r"^[a-z_-]{1,16}$")]] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def shape(self):
        if self.selections is not None and len(self.selections) > 8:
            raise ValueError("Too many selections.")
        if self.criteria is not None and len(self.criteria) > 5:
            raise ValueError("Too many criteria.")
        if self.command in {"start", "resume"}:
            if any(value is not None for value in (self.item, self.value, self.selections, self.criteria, self.event, self.revision)):
                raise ValueError("Start and resume do not accept an answer.")
        else:
            if self.item is None or self.event is None or self.revision is None:
                raise ValueError("This action requires an item, event, and revision.")
        if self.command in {"reveal", "answer", "resend", "next", "hint", "practice-step", "lock-independent", "complete"} and (self.selections is not None or self.criteria is not None):
            raise ValueError("Selections are only accepted by a prompt submission.")
        if self.command == "answer" and self.value is None:
            raise ValueError("Choose an option.")
        if self.command == "send" and (self.selections is None or self.criteria is not None):
            raise ValueError("Choose each prompt part.")
        if self.command == "justification" and (self.criteria is None or self.selections is not None):
            raise ValueError("Choose the details you changed.")
        if self.command not in {"send", "justification"} and (self.selections is not None or self.criteria is not None):
            raise ValueError("This action does not accept selections.")
        if self.command not in {"answer", "reveal"} and self.value is not None:
            raise ValueError("This action does not accept a value.")
        return self


def _record(db, row, stage, item_id, data, *, event_type, correct=None, response_extra=None):
    now = datetime.now(UTC)
    activity = _activity(stage)
    history = [event for event in _events(db, row, stage) if event.item == item_id]
    response = {
        "schemaVersion": 1, "curriculumVersion": VERSION, "worldId": WORLD,
        "lessonId": row.lesson, "activityId": activity, "objectiveIds": OBJECTIVES[stage],
        "itemId": item_id, "eventType": event_type,
        "activityType": "independent_assessment" if stage == "refine-compare" else "practice",
        "independent": stage == "refine-compare", "assistance": [], "hintCount": 0,
        "attemptNumber": 1 + sum(event.response.get("eventType") in {"answer", "send", "local-practice-step", "independent-text-omitted"} for event in history),
        "responseDurationMs": None, "recordedAt": now.isoformat(), "rawTextPersisted": False,
        "eventRequest": {"command": data.command, "item": data.item, "value": data.value,
                         "selections": data.selections, "criteria": data.criteria, "revision": data.revision},
    }
    if response_extra:
        response.update(response_extra)
    db.add(ActivityAttempt(school_id=row.school_id, progress_id=row.id, event_id=data.event,
                           activity=activity, item=item_id, response=response, correct=correct, created_at=now))
    row.revision += 1
    row.updated_at = now


def _replay(db, row, stage, data):
    prior = db.get(ActivityAttempt, (row.id, data.event))
    if prior is None:
        return False
    expected = {"command": data.command, "item": data.item, "value": data.value,
                "selections": data.selections, "criteria": data.criteria, "revision": data.revision}
    if prior.response.get("eventRequest") != expected:
        raise AccessError(409, "EVENT_CONFLICT", "This event was already used.")
    return True


def resolve_build_reply(item: dict, key: dict, selections: dict[str, str]) -> tuple[str, bool]:
    """Return the authored deterministic reply; never return the key to clients."""
    spec = key["reply_spec"]
    correct = selections == key["correct_part_ids"]
    chosen = {part: option for part, option in selections.items()}
    if item["id"] == "PL03-party":
        if chosen["action"] != key["correct_part_ids"]["action"]:
            return spec["wrong_action_reply"], correct
        count = spec["count_by_option"][chosen["count"]]
        values = spec["lists"][chosen["audience"]][:count]
        if chosen["format"] == spec["long_option"]:
            values = [value + spec["long_suffix"] for value in values]
        return "، ".join(values), correct
    if item["id"] == "PL03-story":
        if chosen["action"] == spec["wrong_action_id"]:
            return spec["wrong_action_reply"], correct
        count = spec["count_by_option"][chosen["count"]]
        values = spec["pools"][chosen["audience"]][:count]
        if chosen["format"] == spec["format_bullets_option"]:
            reply = "\n".join(f"• {value}" for value in values)
        else:
            reply = " ".join(values)
        return reply, correct
    if item["id"] == "PL03-space":
        if chosen["action"] == spec["wrong_action_id"]:
            return spec["wrong_action_reply"], correct
        count = spec["count_by_option"][chosen["count"]]
        source = spec["technical_pool"] if chosen["format"] == spec["technical_option"] else spec["pools"][chosen["audience"]]
        return " ".join(source[:count]), correct
    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "This prompt cannot be sent.")


@ROUTE.post("/stations/{stage}")
def station(stage: str, data: StationCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    if stage not in STAGES:
        raise AccessError(404, "LESSON_UNAVAILABLE", "This Prompt Lab station is unavailable.")
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        from app.api.learning import block_reason, release as learning_release, scoped_rows

        learning_data = learning_release()
        source_world = next(world for world in learning_data["worlds"] if world["id"] == WORLD)
        source_node = next(node for node in source_world["lessons"] if node["id"] == stage)
        reason = block_reason(
            source_node,
            scoped_rows(db, student),
            full_preview=bool(db.info.get("full_journey_preview")),
        )
        if reason:
            raise AccessError(403, reason, "This station is not available yet.")
        row = _row(db, student, stage, lock=data.command not in {"start", "resume"})
        if data.command == "start":
            if row is None:
                member = student.membership
                db.execute(insert(LessonProgress).values(
                    school_id=member.school_id, classroom_id=member.classroom_id, membership_id=member.id,
                    lesson=stage, release=VERSION, scene="item-0", revision=1, completed=False,
                ).on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"]))
                row = _row(db, student, stage, lock=True)
            if row is None:
                raise AccessError(503, "CONNECTION_ERROR", "This station could not be opened.")
            if row.release != VERSION:
                raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This station uses another curriculum version.")
            return _public(db, row, stage)
        if row is None or row.release != VERSION:
            if data.command == "resume":
                raise AccessError(404, "PROGRESS_NOT_FOUND", "No saved station was found.")
            raise AccessError(404, "PROGRESS_NOT_FOUND", "Open this station before sending an action.")
        if data.command == "resume":
            return _public(db, row, stage)
        if data.item not in {item["id"] for item in content()["byStage"][stage]}:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "This activity item is unavailable.")
        if _replay(db, row, stage, data):
            result = _public(db, row, stage)
            current = result["current"]
            if stage == "different-prompts" and data.command == "reveal" and current:
                reply = current.get("revealed", {}).get(data.value) if current["id"] == data.item else None
                if reply is not None:
                    result["shownReply"] = {"optionId": data.value, "text": reply}
            return result
        if data.revision != row.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the saved activity and try again.")
        prior_hint = db.get(ActivityHint, (row.id, data.event))
        if prior_hint is not None:
            if prior_hint.item != f"{_activity(stage)}:{data.item}":
                raise AccessError(409, "EVENT_CONFLICT", "This event was already used.")
            result = _public(db, row, stage)
            if stage == "prompt-coach" and data.command == "hint" and prior_hint.hint_index < len(LOCAL_HINTS):
                result["hint"] = LOCAL_HINTS[prior_hint.hint_index]
            return result
        if db.get(ActivityHint, (row.id, data.event)) is not None:
            raise AccessError(409, "EVENT_CONFLICT", "This event was already used.")
        index = _index(row, stage)
        if index >= len(content()["byStage"][stage]) or content()["byStage"][stage][index]["id"] != data.item:
            raise AccessError(409, "INVALID_TRANSITION", "Open the current challenge first.")
        item = content()["byStage"][stage][index]
        key = content()["keys"][item["id"]]
        events = [event for event in _events(db, row, stage) if event.item == item["id"]]
        event_types = {event.response.get("eventType") for event in events}
        now = datetime.now(UTC)

        if data.command == "next":
            if stage == "different-prompts":
                can_advance = "answer" in event_types
            elif stage == "add-context":
                can_advance = "resend" in event_types or any(
                    event.response.get("eventType") == "answer" and event.correct is False for event in events
                )
            elif stage == "create-prompt":
                can_advance = "send" in event_types
            else:
                can_advance = any(event.response.get("eventType") == "local-practice-step" for event in events)
            if not can_advance:
                raise AccessError(409, "INVALID_TRANSITION", "Finish this challenge before continuing.")
            _record(db, row, stage, item["id"], data, event_type="progression", correct=None,
                    response_extra={"textStored": False})
            has_next = index + 1 < len(content()["byStage"][stage])
            row.scene = f"item-{index + 1}" if has_next else "complete"
            row.completed = not has_next
            return _public(db, row, stage)

        if stage == "different-prompts":
            if data.command == "reveal":
                option_ids = {option["id"] for option in item["options"]}
                if data.value not in option_ids:
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose a prompt shown on the screen.")
                if any(event.response.get("eventType") == "reveal" and event.response.get("optionId") == data.value for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "This response is already visible.")
                reply = next(option["reply_ar"] for option in item["options"] if option["id"] == data.value)
                _record(db, row, stage, item["id"], data, event_type="reveal", response_extra={"optionId": data.value})
                result = _public(db, row, stage)
                result["shownReply"] = {"optionId": data.value, "text": reply}
                return result
            if data.command == "answer":
                revealed_ids = {event.response.get("optionId") for event in events if event.response.get("eventType") == "reveal"}
                if revealed_ids != {option["id"] for option in item["options"]}:
                    raise AccessError(409, "INVALID_TRANSITION", "Try both prompts before choosing.")
                if data.value not in {option["id"] for option in item["options"]}:
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose one of the shown prompts.")
                if any(event.response.get("eventType") == "answer" and event.correct is True for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "This comparison is already complete.")
                correct = data.value == key["correct_option_id"]
                _record(db, row, stage, item["id"], data, event_type="answer", correct=correct,
                        response_extra={"optionId": data.value, "firstAttempt": not any(event.response.get("eventType") == "answer" for event in events)})
                return _public(db, row, stage)

        elif stage == "add-context":
            if data.command == "reveal":
                if data.value is not None:
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "This prompt does not accept an option.")
                if "reveal" in event_types:
                    raise AccessError(409, "INVALID_TRANSITION", "This prompt is already visible.")
                _record(db, row, stage, item["id"], data, event_type="reveal")
                return _public(db, row, stage)
            if data.command == "answer":
                if "reveal" not in event_types:
                    raise AccessError(409, "INVALID_TRANSITION", "Reveal the original result first.")
                if data.value not in {option["id"] for option in item["options"]}:
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose one of the details shown.")
                correct = data.value == key["correct_option_id"]
                _record(db, row, stage, item["id"], data, event_type="answer", correct=correct,
                        response_extra={"optionId": data.value, "firstAttempt": not any(event.response.get("eventType") == "answer" for event in events)})
                return _public(db, row, stage)
            if data.command == "resend":
                if not any(event.response.get("eventType") == "answer" and event.correct is True for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "Choose the missing detail before resending.")
                if "resend" in event_types:
                    raise AccessError(409, "INVALID_TRANSITION", "This improved prompt was already sent.")
                _record(db, row, stage, item["id"], data, event_type="resend", response_extra={"promptId": item["id"]})
                return _public(db, row, stage)

        elif stage == "create-prompt":
            if data.command == "send":
                part_map = {part["id"]: {option["id"] for option in part["options"]} for part in item["parts"]}
                if data.selections is None or set(data.selections) != set(item["join_order"]) or any(data.selections.get(part) not in choices for part, choices in part_map.items()):
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Complete each part of the prompt.")
                reply, correct = resolve_build_reply(item, key, data.selections)
                _record(db, row, stage, item["id"], data, event_type="send", correct=correct,
                        response_extra={"selections": data.selections, "simulatedReply": reply,
                                        "firstAttempt": not any(event.response.get("eventType") == "send" for event in events)})
                return _public(db, row, stage)

        elif stage == "prompt-coach":
            if data.command == "hint":
                if not any(event.response.get("eventType") == "local-practice-step" for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "Try writing your prompt before asking for a hint.")
                hint_item = f"{_activity(stage)}:{item['id']}"
                used = len([hint for hint in _hints(db, row, stage) if hint.item == hint_item])
                if used >= len(LOCAL_HINTS):
                    raise AccessError(409, "NO_MORE_HINTS", "There are no more hints for this practice.")
                db.add(ActivityHint(school_id=row.school_id, progress_id=row.id, event_id=data.event,
                                    item=hint_item, hint_index=used, created_at=now))
                row.revision += 1
                row.updated_at = now
                result = _public(db, row, stage)
                result["hint"] = LOCAL_HINTS[used]
                return result
            if data.command == "practice-step":
                _record(db, row, stage, item["id"], data, event_type="local-practice-step", correct=None,
                        response_extra={"textStored": False, "grading": "not-performed-privacy-policy"})
                return _public(db, row, stage)
        else:  # Independent final prompt: metadata only; no child text or grading.
            if data.command == "lock-independent":
                if "independent-text-omitted" in event_types:
                    raise AccessError(409, "INVALID_TRANSITION", "This independent draft is already locked.")
                _record(db, row, stage, item["id"], data, event_type="independent-text-omitted", correct=None,
                        response_extra={"textStored": False, "grading": "not-performed-privacy-policy", "assistance": []})
                return _public(db, row, stage)
            if data.command == "justification":
                if "independent-text-omitted" not in event_types:
                    raise AccessError(409, "INVALID_TRANSITION", "Lock your first independent draft before explaining it.")
                allowed = {option["id"] for option in item["justification_options"]}
                if not data.criteria or not set(data.criteria) <= allowed or len(set(data.criteria)) != len(data.criteria):
                    raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose the details you changed.")
                ids = list(data.criteria)
                if any(event.response.get("eventType") == "justification" for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "Your first explanation is already locked.")
                _record(db, row, stage, item["id"], data, event_type="justification", correct=None,
                        response_extra={"criteriaIds": ids, "grading": "not-performed-privacy-policy", "textStored": False})
                return _public(db, row, stage)
            if data.command == "complete":
                if not any(event.response.get("eventType") == "justification" for event in events):
                    raise AccessError(409, "INVALID_TRANSITION", "Save your explanation before finishing.")
                _record(db, row, stage, item["id"], data, event_type="completion", correct=None,
                        response_extra={"grading": "not-performed-privacy-policy", "textStored": False})
                row.scene = "complete"
                row.completed = True
                return _public(db, row, stage)

        raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "This action does not match the active station.")


@ROUTE.get("/stations/{stage}/result")
def result(stage: str, school_slug: SchoolSlug, token: SessionToken, db: Database):
    if stage not in STAGES:
        raise AccessError(404, "LESSON_UNAVAILABLE", "This Prompt Lab station is unavailable.")
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        row = _row(db, student, stage)
        if row is None or row.release != VERSION:
            raise AccessError(404, "PROGRESS_NOT_FOUND", "No saved station was found.")
        events = _events(db, row, stage)
        return {
            "schemaVersion": 1, "curriculumVersion": VERSION, "worldId": WORLD,
            "lessonId": stage, "activityId": _activity(stage), "objectiveIds": OBJECTIVES[stage],
            "evidenceKind": "activity" if stage == "refine-compare" else "practice", "activityCompleted": row.completed,
            "lessonCompleted": row.completed, "mastery": None, "updatedAt": row.updated_at,
            "rawTextPersisted": False,
            "attempts": [{"id": event.event_id, "itemId": event.item,
                          "eventType": event.response["eventType"], "response": {k: v for k, v in event.response.items() if k in {"optionId", "selections", "firstAttempt", "grading", "textStored", "criteriaIds"}},
                          "correct": event.correct, "recordedAt": event.created_at} for event in events],
            "hints": [{"id": hint.event_id, "itemId": hint.item.split(":", 1)[-1], "index": hint.hint_index,
                       "recordedAt": hint.created_at} for hint in _hints(db, row, stage)],
        }
