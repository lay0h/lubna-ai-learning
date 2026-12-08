"""Authenticated LL-05 capstone and curated Language Lab conversation."""

import json
from copy import deepcopy
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from secrets import SystemRandom, token_urlsafe
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.language_lab import LL05_VERSION, WORLD, roadmap
from app.api.learning import activity_events, principal, release, scoped, scoped_rows
from app.database.learning import ActivityAttempt, LessonProgress
from app.services.access_errors import AccessError
from app.services.world_progression import record_station_completion, require_world_access

LESSON = "ll-transfer"
JOURNEY = "language-journey"
VERSION = LL05_VERSION
JOURNEY_VERSION = "1.0.0-draft.ll05.journey.1"
ACTIVITY = "ll05-final-challenge"
JOURNEY_ACTIVITY = "language-journey-starter"
POSITION = 4
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-05/LABNA_LL05_Final_Challenge_Pack"
RANDOM = SystemRandom()
router = APIRouter(prefix="/v1/schools/{school_slug}/learning/language/v1", tags=["LL-05"])


@lru_cache
def load(name: str):
    return json.loads((PACK / name).read_text(encoding="utf-8"))


def curated():
    return {item["id"]: item for item in load("content/curated_conversation.draft.json")["items"]}


def journey_row(db, student, *, lock=False):
    query = select(LessonProgress).where(
        *scoped(student), LessonProgress.lesson == JOURNEY
    )
    return db.scalar(query.with_for_update() if lock else query)


def final_row(db, student, *, lock=False):
    query = select(LessonProgress).where(
        *scoped(student), LessonProgress.lesson == LESSON
    )
    return db.scalar(query.with_for_update() if lock else query)


def public_journey(db, student, progress=None):
    state = progress.visual_plan if progress is not None else {"starterQuestionId": None}
    item = curated().get(state.get("starterQuestionId"))
    rows = scoped_rows(db, student)
    final = final_row(db, student)
    locked = bool(final and final.visual_plan and final.visual_plan.get("starterQuestionId"))
    return {
        "version": JOURNEY_VERSION,
        "sourceVersion": VERSION,
        "revision": progress.revision if progress else 1,
        "selected": ({"id": item["id"], "question": item["question_ar"]} if item else None),
        "questions": ([{"id": value["id"], "question": value["question_ar"]} for value in curated().values()]
                      if not item else []),
        "showPicker": item is None and not bool(rows.get("ll-01") and rows["ll-01"].completed),
        "legacyPicker": item is None and bool(rows.get("ll-01") and rows["ll-01"].completed),
        "locked": locked,
        "afterQuestion": load("content/journey_copy.draft.json")["after_question_ar"],
        "intro": load("content/journey_copy.draft.json")["intro_ar"],
    }


class JourneyCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["resume", "select-starter"]
    value: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def value_matches_command(self):
        if (self.value is not None) != (self.command == "select-starter"):
            raise ValueError("Choose one curated question.")
        return self


@router.post("/journey")
def journey(data: JourneyCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        final = final_row(db, student, lock=data.command == "select-starter")
        progress = journey_row(db, student, lock=data.command == "select-starter")
        if data.command == "resume":
            if progress is not None and progress.release != JOURNEY_VERSION:
                raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This journey is pinned to another version.")
            return public_journey(db, student, progress)

        if data.event is None or data.revision is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Reload the journey and choose again.")
        if data.value not in curated():
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose a question from the list.")
        if progress is None:
            member = student.membership
            progress = LessonProgress(
                id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                membership_id=member.id, lesson=JOURNEY, release=JOURNEY_VERSION,
                scene="entry", revision=1, completed=False,
                visual_plan={"starterQuestionId": None, "sourceVersion": VERSION},
            )
            db.add(progress)
            db.flush()
        if progress.release != JOURNEY_VERSION:
            raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This journey is pinned to another version.")

        signature = [data.command, data.value, data.revision]
        prior = db.get(ActivityAttempt, (progress.id, data.event))
        if prior is not None:
            if prior.response.get("command") != signature:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            return public_journey(db, student, progress)
        if progress.revision != data.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the journey before choosing.")
        if final is not None and ((final.visual_plan or {}).get("index", 0) > 0 or final.completed):
            raise AccessError(409, "STARTER_LOCKED", "The opening question is already part of this challenge.")

        state = deepcopy(progress.visual_plan)
        prior_id = state.get("starterQuestionId")
        if prior_id and prior_id != data.value and final is not None:
            raise AccessError(409, "STARTER_LOCKED", "The opening question is already part of this challenge.")
        item = curated()[data.value]
        rows = scoped_rows(db, student)
        selected_at_entry = not bool(rows.get("ll-01") and rows["ll-01"].completed)
        state.update(starterQuestionId=item["id"], sourceVersion=VERSION,
                     selectedAtEntry=selected_at_entry)
        now = datetime.now(UTC)
        db.add(ActivityAttempt(
            school_id=progress.school_id, progress_id=progress.id, event_id=data.event,
            activity=JOURNEY_ACTIVITY, item="starter-question", correct=None, created_at=now,
            response={
                "schemaVersion": 1, "command": signature, "curriculumVersion": JOURNEY_VERSION,
                "worldId": WORLD, "lessonId": JOURNEY, "activityType": "teaching",
                "independent": False, "assistance": [], "hintCount": 0,
                "attemptNumber": 1 + sum(entry.item == "starter-question" for entry in activity_events(db, ActivityAttempt, progress)),
                "selectedQuestionId": item["id"], "sourceVersion": VERSION,
                "recordedAt": now.isoformat(),
            },
        ))
        progress.visual_plan = state
        progress.revision += 1
        progress.updated_at = now

        if final is not None and final.release == VERSION:
            final_state = deepcopy(final.visual_plan)
            final_state["starterQuestionId"] = item["id"]
            final_state["starterQuestionVersion"] = VERSION
            final_state["starterSelectedAtEntry"] = selected_at_entry
            final.visual_plan = final_state
            final.revision += 1
            final.updated_at = now
        return public_journey(db, student, progress)


def fresh_state(run: int, starter_id: str | None = None, selected_at_entry: bool = False):
    return {
        "run": run, "index": 0, "questionIndex": 0, "assessment": [],
        "starterQuestionId": starter_id, "starterQuestionVersion": VERSION if starter_id else None,
        "starterSelectedAtEntry": selected_at_entry,
        "reviewNeeded": False,
    }


def assign(entries):
    bank = load("server-review/question_bank.draft.json")
    keys = load("server-review/answer_key.protected.json")
    if len(bank) != 16 or {item["id"] for item in bank} != set(keys):
        raise AccessError(503, "ASSESSMENT_UNAVAILABLE", "The challenge bank could not be verified.")
    exposed = {item_id for entry in entries for item_id in entry.response.get("assignedItems", [])}
    assigned = []
    for strand in load("content/lesson.json")["round"]["strands"]:
        eligible = [item for item in bank if item["strand"] == strand["id"] and item["id"] not in exposed]
        if not eligible:
            return []
        item = RANDOM.choice(eligible)
        options = [{"id": option["id"], "text_ar": option["text_ar"], "opaque": token_urlsafe(18),
                    **({"assetId": item["asset_ids"][index]}
                       if index < len(item.get("asset_ids", [])) else {})}
                   for index, option in enumerate(item["options"])]
        RANDOM.shuffle(options)
        assigned.append({
            "id": item["id"], "strand": item["strand"], "subskill": item["subskill"],
            "prompt_ar": item["prompt_ar"], "asset_ids": item.get("asset_ids", []), "options": options,
        })
    RANDOM.shuffle(assigned)
    return assigned


def public(progress):
    state = progress.visual_plan
    content = load("content/lesson.json")
    item_map = curated()
    starter = item_map.get(state.get("starterQuestionId"))
    index = state["index"]
    result = {
        "experience": "ll05-final", "version": VERSION, "index": index,
        "revision": progress.revision, "complete": index >= 2, "mastery": None,
        "run": state["run"], "steps": [
            {"id": "intro", "title": content["title_ar"], "dialogue": (
                content["intro_ar"] if starter and state.get("starterSelectedAtEntry") else
                "اخترنا سؤالًا نرجع له. خلنا نشوف وش اكتشفت عن طريقة كلامي." if starter else
                "ما اخترنا سؤالًا في بداية الرحلة. اختر سؤالًا الآن عشان نرجع له بعد التحديات."
            )},
            {"id": "challenge", "title": "تحدي مستكشف اللغة", "dialogue": "خذ وقتك، واقرأ كل سؤال زين قبل ما تؤكد إجابتك."},
        ],
        "starter": ({"id": starter["id"], "question": starter["question_ar"],
                     **({"answer": starter["answer_ar"], "answerLabel": "إجابة تعليمية جاهزة"} if index >= 2 else {})}
                    if starter else None),
        "starterQuestions": ([{"id": value["id"], "question": value["question_ar"]} for value in item_map.values()]
                             if index == 0 and starter is None else []),
        "closing": (content["closing_ar"] if state.get("starterSelectedAtEntry") else
                    "أحسنت! خلصت التحديات. خلنا نرجع للسؤال اللي اخترناه."), "award": content["award_ar"],
        "bridge": content["bridge_ar"], "reviewNeeded": state["reviewNeeded"],
    }
    if index == 1:
        if state["reviewNeeded"] or not state["assessment"]:
            result["reviewNeeded"] = True
        else:
            item = state["assessment"][state["questionIndex"]]
            result["question"] = {
                "number": state["questionIndex"] + 1, "total": len(state["assessment"]),
                "strand": item["strand"], "strandTitle": next(
                    strand["title_ar"] for strand in content["round"]["strands"] if strand["id"] == item["strand"]
                ),
                "prompt": item["prompt_ar"], "assetIds": item["asset_ids"],
                "options": [{"id": option["opaque"], "text": option["text_ar"],
                             **({"assetId": option["assetId"]} if option.get("assetId") else {})}
                            for option in item["options"]],
            }
    return result


class FinalCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "next", "answer", "restart"]
    value: Annotated[str, Field(min_length=1, max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def value_matches_command(self):
        if (self.value is not None) != (self.command == "answer"):
            raise ValueError("Confirm only an option shown in the active question.")
        return self


def scoped_rows_for(db, student):
    return scoped_rows(db, student)


def transition(state, data, entries):
    index, command = state["index"], data.command
    if command == "next" and index == 0:
        if not state.get("starterQuestionId"):
            raise AccessError(409, "STARTER_REQUIRED", "Choose the question to revisit first.")
        state["assessment"] = assign(entries)
        state["reviewNeeded"] = not state["assessment"]
        state["index"] = 1
        return {"itemId": "ll05-assignment", "activityType": "teaching",
                "assignedItems": [item["id"] for item in state["assessment"]],
                "assessmentStatus": "assigned" if state["assessment"] else "fresh_inventory_exhausted"}
    if command == "answer" and index == 1 and state["assessment"] and not state["reviewNeeded"]:
        item = state["assessment"][state["questionIndex"]]
        option = next((option for option in item["options"] if option["opaque"] == data.value), None)
        if option is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "اختر إجابة من السؤال الظاهر.")
        key = load("server-review/answer_key.protected.json")[item["id"]]["correct_option_id"]
        details = {
            "itemId": item["id"], "objectiveId": item["strand"], "strandId": item["strand"],
            "subskillId": item["subskill"], "questionVersion": VERSION,
            "answer": option["id"], "correct": option["id"] == key,
            "activityType": "independent-assessment", "independent": True,
            "assistance": [], "hintCount": 0,
            "assetIds": item["asset_ids"],
        }
        state["questionIndex"] += 1
        if state["questionIndex"] >= len(state["assessment"]):
            state["index"] = 2
        return details
    if command == "restart" and index >= 2:
        state.update(fresh_state(state["run"] + 1, state.get("starterQuestionId"),
                                 state.get("starterSelectedAtEntry", False)))
        return {"itemId": f"ll05-run-{state['run']}", "activityType": "teaching", "restarted": True}
    raise AccessError(409, "INVALID_TRANSITION", "Finish the current step before continuing.")


def new_progress(db, student, starter_id, selected_at_entry):
    member = student.membership
    progress = LessonProgress(
        id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
        membership_id=member.id, lesson=LESSON, release=VERSION, scene="intro",
        revision=1, completed=False, visual_plan=fresh_state(1, starter_id, selected_at_entry),
    )
    db.add(progress)
    db.flush()
    return progress


@router.post("/ll-transfer")
def run(data: FinalCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        rows = scoped_rows_for(db, student)
        world = next(entry for entry in release()["worlds"] if entry["id"] == WORLD)
        node = roadmap(
            world,
            rows,
            full_preview=bool(db.info.get("full_journey_preview")),
        )["lessons"][POSITION]
        if not node["playable"]:
            raise AccessError(403, node["reason"] or "PREREQUISITES_REQUIRED", "أكمل المحطة السابقة أولًا.")

        identity = (*scoped(student), LessonProgress.lesson == LESSON)
        row = db.scalar(select(LessonProgress).where(*identity).with_for_update())
        if data.command == "start":
            if row is None:
                saved_journey = journey_row(db, student)
                starter_id = (saved_journey.visual_plan.get("starterQuestionId") if saved_journey else None)
                selected_at_entry = bool(saved_journey and saved_journey.visual_plan.get("selectedAtEntry"))
                row = new_progress(db, student, starter_id, selected_at_entry)
            elif row.release != VERSION:
                raise AccessError(409, "CONTENT_VERSION_MISMATCH", "This challenge is pinned to another version.")
            return public(row)
        if row is None or row.release != VERSION:
            raise AccessError(404, "PROGRESS_NOT_FOUND", "No LL-05 challenge is in progress.")
        if data.command == "resume":
            return public(row)
        if data.event is None or data.revision is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Reload the challenge and try again.")
        signature = [data.command, data.value, data.revision]
        prior = db.get(ActivityAttempt, (row.id, data.event))
        if prior is not None:
            if prior.response.get("command") != signature:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            return public(row)
        if row.revision != data.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the saved challenge.")
        state = deepcopy(row.visual_plan)
        entries = activity_events(db, ActivityAttempt, row)
        details = transition(state, data, entries)
        item_id = details.pop("itemId")
        now = datetime.now(UTC)
        db.add(ActivityAttempt(
            school_id=row.school_id, progress_id=row.id, event_id=data.event,
            activity=ACTIVITY, item=item_id, correct=details.pop("correct", None), created_at=now,
            response={
                "schemaVersion": 1, "command": signature, "curriculumVersion": VERSION,
                "worldId": WORLD, "lessonId": LESSON, "activityId": ACTIVITY,
                "attemptNumber": 1 + sum(entry.item == item_id for entry in entries),
                "responseDurationMs": max(0, int((now - row.updated_at).total_seconds() * 1000)),
                "activityType": details.pop("activityType"),
                "independent": details.pop("independent", False),
                "assistance": details.pop("assistance", []), "hintCount": details.pop("hintCount", 0),
                "recordedAt": now.isoformat(), **details,
            },
        ))
        row.visual_plan = state
        row.revision += 1
        row.updated_at = now
        row.scene = "complete" if state["index"] >= 2 else "assessment" if state["index"] == 1 else "intro"
        if not row.completed and state["index"] >= 2:
            row.completed = True
            record_station_completion(db, student, row.lesson)
        return public(row)
