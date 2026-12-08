"""Authenticated LL-02 library, reproducible analysis and independent evidence."""
import json
import re
import unicodedata
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID, uuid4
from secrets import token_urlsafe

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.language_lab import RANDOM, WORLD, roadmap, router
from app.api.learning import activity_events, principal, release, scoped, scoped_rows
from app.database.learning import ActivityAttempt, LessonProgress
from app.services.access_errors import AccessError
from app.services.world_progression import record_station_completion, require_world_access

LESSON = "patterns"
VERSION = "1.0.0-draft.ll02.library.1"
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-02/LABNA_LL02_Integration_Pack"
STRANDS = ("frequency", "relationship", "data_change", "limits")
VALUED = {"choose", "word", "neighbor", "predict", "compare", "compare-word", "answer"}


@lru_cache
def load(file):
    return json.loads((PACK / file).read_text(encoding="utf8"))


@lru_cache
def books():
    return {book["id"]: book for book in load("content/books.json")["books"]}


def words(text):
    normalized = unicodedata.normalize("NFC", text)
    bare = "".join(c for c in normalized if c != "\u0640" and not unicodedata.category(c).startswith("M"))
    return re.findall(r"[\u0621-\u063A\u0641-\u064A]+", bare)


@lru_cache
def analysis(book_id):
    policy = set(load("content/analysis_policy.json")["stopwords"])
    frequency = Counter()
    sentence_ids = defaultdict(list)
    pairs = defaultdict(lambda: defaultdict(list))
    for sentence in books()[book_id]["sentences"]:
        terms = [word for word in words(sentence["text"]) if word not in policy]
        frequency.update(terms)
        distinct = set(terms)
        for word in distinct:
            sentence_ids[word].append(sentence["id"])
            for other in distinct - {word}:
                pairs[word][other].append(sentence["id"])
    return {
        "frequency": [{"word": w, "count": n, "sentence_ids": sentence_ids[w]}
                      for w, n in sorted(frequency.items(), key=lambda pair: (-pair[1], pair[0]))],
        "relationships": {w: [{"word": other, "count": len(ids), "sentence_ids": ids}
                              for other, ids in sorted(pairs[w].items(), key=lambda pair: (-len(pair[1]), pair[0]))]
                          for w in sorted(frequency)},
    }


def match(book_id, word):
    return next((row for row in analysis(book_id)["frequency"] if row["word"] == word), None)


def neighbors(book_id, word):
    return analysis(book_id)["relationships"].get(word, [])[:3]


def sentences(book_id, ids):
    return [sentence for sentence in books()[book_id]["sentences"] if sentence["id"] in ids]


def shared_words(left, right):
    right_words = {row["word"] for row in analysis(right)["frequency"]}
    return [row["word"] for row in analysis(left)["frequency"] if row["word"] in right_words]


def comparison(state):
    left, right = state["comparison"]
    candidates = shared_words(left, right)
    if not candidates:
        return {"words": [], "cards": []}
    word = state["compareWord"] or candidates[0]
    cards = []
    for book in (left, right):
        row = match(book, word)
        cards.append({"id": book, "title": books()[book]["title_ar"], "count": row["count"],
                      "neighbors": neighbors(book, word), "sentences": sentences(book, row["sentence_ids"])})
    return {"words": candidates, "word": word, "cards": cards}


def fresh(run):
    return {"run": run, "index": 0, "book": None, "word": None, "neighbor": None, "prediction": None,
            "comparison": None, "compareWord": None, "assessment": [], "question": 0}


def assign(entries, bank=None, strands=STRANDS):
    exposed = {item for entry in entries for item in entry.response.get("assignedItems", [])}
    if bank is None:
        bank = load("server-review/question_bank.draft.json")
    assigned = []
    for objective in strands:
        eligible = [item for item in bank if item["objective"] == objective and item["type"] == "independent"
                    and item["id"] not in exposed]
        if not eligible:
            return []
        item = RANDOM.choice(eligible)
        options = [{**option, "opaque": token_urlsafe(12)} for option in item["options"]]
        RANDOM.shuffle(options)
        assigned.append({**item, "options": options})
    return assigned


def view(row):
    state = row.visual_plan
    index = state["index"]
    lesson = load("content/lesson.json")
    result = {"index": index, "revision": row.revision, "complete": index == 5, "mastery": None,
              "steps": [{key: step[key] for key in ("id", "title", "dialogue")} for step in lesson["steps"]],
              "closing": lesson["closing"]}
    if index in {0, 3}:
        result["books"] = [{"id": book["id"], "title": book["title_ar"]} for book in books().values()]
    if index < 4:
        result["selected"] = state["book"]
    if index == 0 and state["book"]:
        result["reader"] = books()[state["book"]]["sentences"]
    if index in {1, 2}:
        book_id, word = state["book"], state["word"]
        result.update(words=analysis(book_id)["frequency"][:10], activeWord=word)
        if word:
            if index == 1:
                result["evidence"] = sentences(book_id, match(book_id, word)["sentence_ids"])
            else:
                related = neighbors(book_id, word)
                result["related"] = related
                chosen = next((item for item in related if item["word"] == state["neighbor"]), None)
                if chosen:
                    result["evidence"] = sentences(book_id, chosen["sentence_ids"])
    if index == 3:
        result.update(prediction=state["prediction"], bridge=lesson["bridge"])
        if state["comparison"]:
            result["comparison"] = comparison(state)
    if index == 4:
        result["reviewNeeded"] = not state["assessment"]
        if state["assessment"]:
            item = state["assessment"][state["question"]]
            result["question"] = {"number": state["question"] + 1, "prompt": item["prompt_ar"],
                                  "options": [{"id": opt["opaque"], "text": opt["text_ar"]} for opt in item["options"]]}
    return result


class LibraryCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "choose", "next", "back", "word", "neighbor",
                     "predict", "compare", "guided", "compare-word", "answer", "restart"]
    value: Annotated[str, Field(max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def validate_value(self):
        if (self.value is not None) != (self.command in VALUED):
            raise ValueError("Use the curated activity inputs.")
        return self


def step(state, data, entries):
    index, command, value = state["index"], data.command, data.value
    book_id = state["book"]
    details = {}
    if command == "choose" and index == 0 and value in books():
        state.update(book=value, word=None, neighbor=None, prediction=None, comparison=None, compareWord=None)
    elif command == "word" and index in {1, 2} and value in {item["word"] for item in analysis(book_id)["frequency"][:10]}:
        state.update(word=value, neighbor=None)
        if index == 1:
            details["sentenceIds"] = match(book_id, value)["sentence_ids"]
    elif command == "neighbor" and index == 2:
        item = next((item for item in neighbors(book_id, state["word"]) if item["word"] == value), None)
        if item is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose an available related word.")
        state["neighbor"] = value
        details.update(neighbor=value, sentenceIds=item["sentence_ids"])
    elif command == "predict" and index == 3 and value in {"change", "same", "unsure"}:
        state.update(prediction=value, comparison=None, compareWord=None)
    elif command == "compare" and index == 3 and state["prediction"] and value in books() and value != book_id:
        state.update(comparison=[book_id, value], compareWord=None)
    elif command == "guided" and index == 3 and state["prediction"]:
        guide = load("content/analysis_policy.json")["comparison"]
        state.update(comparison=guide["books"], compareWord=guide["word"])
    elif command == "compare-word" and index == 3 and state["comparison"] and value in shared_words(*state["comparison"]):
        state["compareWord"] = value
    elif command == "next" and ((index == 0 and book_id) or (index in {1, 2} and state["word"])
                                or (index == 3 and state["comparison"] and comparison(state)["cards"])):
        state["index"] += 1
        state.update(word=None, neighbor=None)
        if index == 3:
            state["assessment"] = assign(entries)
            details["assignedItems"] = [item["id"] for item in state["assessment"]]
    elif command == "back" and 0 < index < 4:
        state["index"] -= 1
        state.update(word=None, neighbor=None)
    elif command == "answer" and index == 4 and state["assessment"]:
        item = state["assessment"][state["question"]]
        option = next((opt for opt in item["options"] if opt["opaque"] == value), None)
        if option is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose an option from the active question.")
        correct = load("server-review/answer_key.protected.json")[item["id"]] == option["id"]
        details.update(itemId=item["id"], objectiveId=item["objective"], questionVersion=VERSION,
                       activityType="independent-assessment", independent=True, answer=option["id"], correct=correct)
        state["question"] += 1
        if state["question"] == len(STRANDS):
            state["index"] = 5
    elif command == "restart" and index == 5:
        state.update(fresh(state["run"] + 1))
    else:
        raise AccessError(409, "INVALID_TRANSITION", "Finish the current library activity first.")
    if index == 3 and command in {"compare", "compare-word", "guided"}:
        compared = comparison(state)
        details.update(comparisonBooks=state["comparison"], comparisonWord=compared.get("word"),
                       sentenceIds=[sentence["id"] for card in compared["cards"] for sentence in card["sentences"]])
    return details


@router.post("/patterns")
def run(data: LibraryCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    return run_station(data, school_slug, token, db, lesson=LESSON, version=VERSION,
                       activity="ll02-library", position=1, steps=load("content/lesson.json")["steps"],
                       fresh_state=fresh, transition=step, public=view, evidence_context=library_context)


def library_context(state, scene):
    return {"bookId": state["book"], "word": state["word"], "prediction": state["prediction"],
            "booksVersion": load("content/books.json")["version"],
            "analysisPolicyVersion": load("content/analysis_policy.json")["version"],
            "activityType": "practice" if scene in {"frequency", "relationships", "compare"} else "teaching"}


def run_station(data, school_slug, token, db, *, lesson, version, activity, position, steps,
                fresh_state, transition, public, evidence_context):
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        world = next(entry for entry in release()["worlds"] if entry["id"] == WORLD)
        node = roadmap(
            world,
            scoped_rows(db, student),
            full_preview=bool(db.info.get("full_journey_preview")),
        )["lessons"][position]
        if not node["playable"]:
            raise AccessError(403, node["reason"], "Finish the previous station first.")
        identity = (*scoped(student), LessonProgress.lesson == lesson)
        member = student.membership
        if data.command == "start" and db.scalar(select(LessonProgress.id).where(*identity)) is None:
            db.execute(insert(LessonProgress).values(
                id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                membership_id=member.id, lesson=lesson, release=version, scene=steps[0]["id"],
                revision=1, completed=False, visual_plan=fresh_state(1),
            ).on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"]))
        row = db.scalar(select(LessonProgress).where(*identity).with_for_update())
        if row is None or row.release != version:
            raise AccessError(404, "PROGRESS_NOT_FOUND", "No versioned station progress is available.")
        if data.command in {"start", "resume"}:
            return public(row)
        if data.event is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "An event ID is required.")
        signature = [data.command, data.value, data.revision]
        prior = db.get(ActivityAttempt, (row.id, data.event))
        if prior is not None:
            if prior.response["command"] != signature:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            return public(row)
        if row.revision != data.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the saved library progress.")
        state = deepcopy(row.visual_plan)
        entries = activity_events(db, ActivityAttempt, row)
        scene = row.scene
        details = transition(state, data, entries)
        item = details.pop("itemId", scene)
        now = datetime.now(UTC)
        db.add(ActivityAttempt(
            school_id=row.school_id, progress_id=row.id, event_id=data.event, activity=activity,
            item=item, correct=details.pop("correct", None), created_at=now,
            response={"schemaVersion": 2, "command": signature, "curriculumVersion": version, "lessonId": lesson,
                      "worldId": WORLD, "sceneId": scene, "run": state["run"],
                      "independent": False, "hintCount": 0,
                      "attemptNumber": 1 + sum(entry.item == item for entry in entries),
                      "responseDurationMs": max(0, int((now - row.updated_at).total_seconds() * 1000)),
                      **evidence_context(state, scene), **details},
        ))
        row.visual_plan = state
        row.revision += 1
        row.updated_at = now
        row.scene = steps[state["index"]]["id"] if state["index"] < len(steps) else "complete"
        if not row.completed and state["index"] >= len(steps):
            row.completed = True
            record_station_completion(db, student, row.lesson)
        return public(row)
