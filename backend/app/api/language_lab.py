"""Local, authenticated LL-01 runtime and T03 evidence."""

import hashlib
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
from app.api.learning import activity_events, block_reason, principal, release, scoped, scoped_rows
from app.database.learning import ActivityAttempt, LessonProgress
from app.services.access_errors import AccessError
from app.services.profiles import get_profile
from app.services.world_progression import record_station_completion, require_world_access

LESSON = "ll-01"
VERSION = "1.0.0-draft.ll01.1"
LL04_VERSION = "1.1.0-draft.ll04.reply.1"
LL05_VERSION = "1.0.0-draft.ll05.final.1"
WORLD = "language_lab"
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-01/LABNA_LL01_Integration_Pack"
RANDOM = SystemRandom()
router = APIRouter(prefix="/v1/schools/{school_slug}/learning/language/v1", tags=["LL-01"])


@lru_cache
def load(file):
    return json.loads((PACK / file).read_text(encoding="utf8"))


@lru_cache
def tokenizer():
    try:
        import sentencepiece
    except ImportError:
        raise AccessError(503, "TOKENIZER_UNAVAILABLE", "Install the local tokenizer runtime.") from None
    model = PACK / "tokenizer/labna_demo_ar.model"
    identity = load("tokenizer/manifest.json")
    if (getattr(sentencepiece, "__version__", None) != identity["library_version"]
            or hashlib.sha256(model.read_bytes()).hexdigest() != identity["model_sha256"]):
        raise AccessError(503, "TOKENIZER_UNAVAILABLE", "The tokenizer identity could not be verified.")
    return sentencepiece.SentencePieceProcessor(model_file=str(model))


def encode(text):
    runtime = tokenizer()
    ids = runtime.encode(text, out_type=int)
    return {"ids": ids, "pieces": runtime.id_to_piece(ids), "decoded": runtime.decode(ids)}


@lru_cache
def learner_copy():
    return json.loads((PACK.parent / "learner-copy.ar.json").read_text(encoding="utf-8"))


def roadmap(world, rows, *, full_preview=False):
    original = {node["id"]: node for node in world["lessons"]}
    stations = [
        (LESSON, load("content/lesson.json")["title_ar"], "قسّم الجملة وجرّب كيف يغيّر الترتيب معناها."),
        ("patterns", "كيف تعلمت الكلام؟", "اختر كتابًا وشوف وش الكلمات اللي تتكرر وتجي مع بعض."),
        ("context", "كيف أعرف وش تقصد؟", "شوف كيف تساعدك الكلمات اللي حولها تعرف وش المقصود."),
        ("prediction", "كيف أرد عليك؟", "اكتشف كيف تتكوّن التكملة كلمة وراء كلمة."),
        ("ll-transfer", "الحين عرفت سري!", "ارجع لسؤالك الأول وجرّب أربع تحديات."),
    ]
    results = []
    for index, (key, title, summary) in enumerate(stations, 1):
        node = original.get(key, {})
        prerequisite = {"patterns": LESSON, "context": "patterns", "prediction": "context",
                        "ll-transfer": "prediction"}.get(key)
        if prerequisite:
            node = {**node, "requires": list(dict.fromkeys([*node.get("requires", []), prerequisite]))}
        reason = block_reason(node, rows, full_preview=full_preview)
        row = rows.get(key)
        playable = key in {LESSON, "patterns", "context", "prediction", "ll-transfer"} and reason is None
        state = ("completed" if row and row.completed else "current" if row else "available") if playable else (
            "locked" if reason else "unfinished"
        )
        results.append({**node, "id": key, "title": title, "summary": summary, "alias": f"LL-{index:02}",
                        "state": state, "playable": playable, "reason": reason,
                        **({"presentation": "language-v1"} if playable and
                           (key not in {"prediction", "ll-transfer"} or row is None or
                            key == "prediction" and row.release == LL04_VERSION or
                            key == "ll-transfer" and row.release == LL05_VERSION) else {})})
    return {**world, "lessons": results}


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "next", "back", "choose", "split", "tokenize", "order", "answer", "restart"]
    value: Annotated[str, Field(max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def value_matches_command(self):
        if (self.value is not None) != (self.command in {"choose", "order", "answer"}):
            raise ValueError("Only a supplied choice ID or order may be submitted.")
        return self


def select_sentences(interests):
    library = load("content/sentences.json")
    aliases = {"art_design": "art", "robotics": "robots"}
    groups = {aliases.get(key, key) for key in interests}
    eligible = [item for item in library if item["interest_key_proposed"] in groups]
    return RANDOM.sample(eligible or library, 3), bool(eligible)


def plan(interests, entries, run_number):
    sentences, personalized = select_sentences(interests)
    return {"scene": 0, "sentences": sentences, "personalized": personalized, "sentence": None,
            "split": False, "tokenized": False, "orders": [], "orderFeedback": None,
            "orderId": RANDOM.choice(load("content/order_activities.json"))["id"],
            "assessment": [], "question": 0, "run": run_number,
            "openedAt": datetime.now(UTC).isoformat()}


def assign(entries):
    exposed = {item for entry in entries for item in entry.response.get("assignedItems", [])}
    bank = load("server-review/question_bank.draft.json")["assessment"]
    saved = []
    for objective in load("content/lesson.json")["check_plan"]["strands"]:
        fresh = [item for item in bank if item["objective_id"] == objective and item["id"] not in exposed]
        if not fresh:
            return []
        item = RANDOM.choice(fresh)
        options = [{"opaque": token_urlsafe(12), **entry} for entry in item["options"]]
        RANDOM.shuffle(options)
        saved.append({**item, "options": options})
    return saved


def order_activity(state):
    return next(item for item in load("content/order_activities.json") if item["id"] == state["orderId"])


def view(row):
    state = row.visual_plan
    lesson = load("content/lesson.json")
    copy = learner_copy()
    scenes = [{"id": scene["id"], "title_ar": scene["title_ar"],
               "companion_ar": copy["scenes"][scene["id"]]} for scene in lesson["scenes"]]
    index = state["scene"]
    sentence = next((item for item in state["sentences"] if item["id"] == state["sentence"]), None)
    result = {"revision": row.revision, "index": index, "scenes": scenes,
              "complete": index == 5, "mastery": None, "closing": copy["closing"]}
    if index < 4:
        result["sentence"] = sentence
    if index == 0:
        result.update(choices=state["sentences"], personalized=state["personalized"])
    if index == 1 and state["split"]:
        result["words"] = sentence["text_ar"].split()
    if index == 2 and state["tokenized"]:
        result["tokens"] = encode(sentence["text_ar"])
    if index == 3:
        activity = order_activity(state)
        result.update(order={key: activity[key] for key in ("tiles", "prompt_ar")},
                      orders=state["orders"], orderFeedback=state["orderFeedback"])
    if index == 4:
        result["reviewNeeded"] = not state["assessment"]
        if state["assessment"]:
            item = state["assessment"][state["question"]]
            result["question"] = {"number": state["question"] + 1, "prompt": item["prompt_ar"],
                                  "options": [{"id": option["opaque"], "text": option["text_ar"]}
                                              for option in item["options"]]}
    return result


def transition(state, data, entries, interests):
    scene, command, value = state["scene"], data.command, data.value
    evidence = {}
    if command == "choose" and scene == 0 and value in {item["id"] for item in state["sentences"]}:
        state.update(sentence=value, split=False, tokenized=False)
    elif command == "split" and scene == 1:
        state["split"] = True
    elif command == "tokenize" and scene == 2:
        tokenizer()
        state["tokenized"] = True
        evidence["tokenizerFingerprint"] = load("tokenizer/manifest.json")["model_sha256"]
    elif command == "order" and scene == 3 and value in {"012", "021", "102", "120", "201", "210"}:
        item = order_activity(state)
        order = [int(index) for index in value]
        correct = order in item["accepted_orders"]
        if correct and order not in state["orders"]:
            state["orders"].append(order)
        state["orderFeedback"] = correct
        evidence.update(itemId=item["id"], activityType="practice", objectiveId="order", answer=order,
                        correct=correct, assistance=["prior_practice_feedback"] if any(
                            entry.item == item["id"] for entry in entries) else [])
    elif command == "next" and ((scene == 0 and state["sentence"]) or (scene == 1 and state["split"])
                                or (scene == 2 and state["tokenized"])
                                or (scene == 3 and isinstance(state.get("orderFeedback"), bool))):
        state["scene"] += 1
        if scene == 3:
            state["assessment"] = assign(entries)
            evidence["assignedItems"] = [item["id"] for item in state["assessment"]]
    elif command == "back" and 0 < scene < 4:
        state["scene"] -= 1
    elif command == "answer" and scene == 4 and state["assessment"]:
        item = state["assessment"][state["question"]]
        option = next((entry for entry in item["options"] if entry["opaque"] == value), None)
        if option is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose an option from the active question.")
        key = load("server-review/answer_key.protected.json")[item["id"]]
        evidence.update(itemId=item["id"], objectiveId=item["objective_id"], questionVersion=item["version"],
                        activityType="independent-assessment", independent=True, answer=option["id"],
                        correct=option["id"] == key["correct_option_id"])
        state["question"] += 1
        if state["question"] == len(state["assessment"]):
            state["scene"] = 5
    elif command == "restart" and scene == 5:
        state.update(plan(interests, entries, state["run"] + 1))
    else:
        raise AccessError(409, "INVALID_TRANSITION", "Finish the current activity before continuing.")
    return evidence


@router.post("/ll-01")
def run(data: Command, school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        student = principal(db, school_slug, token)
        require_world_access(db, student, WORLD)
        world = next(entry for entry in release()["worlds"] if entry["id"] == WORLD)
        node = roadmap(
            world,
            scoped_rows(db, student),
            full_preview=bool(db.info.get("full_journey_preview")),
        )["lessons"][0]
        if not node["playable"]:
            raise AccessError(403, node["reason"], "This station is locked.")
        identity = (*scoped(student), LessonProgress.lesson == LESSON)
        member = student.membership
        if data.command == "start" and db.scalar(select(LessonProgress.id).where(*identity)) is None:
            state = plan(get_profile(db, student).interests, [], 1)
            db.execute(insert(LessonProgress).values(
                id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                membership_id=member.id, lesson=LESSON, release=VERSION, scene="ll01-s01",
                revision=1, completed=False, visual_plan=state,
            ).on_conflict_do_nothing(index_elements=["school_id", "membership_id", "lesson"]))
        row = db.scalar(select(LessonProgress).where(*identity).with_for_update())
        if row is None or row.release != VERSION:
            raise AccessError(404, "PROGRESS_NOT_FOUND", "No LL-01 draft progress is available.")
        if data.command in {"start", "resume"}:
            return view(row)
        if data.event is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "An event ID is required.")
        signature = [data.command, data.value, data.revision]
        prior = db.get(ActivityAttempt, (row.id, data.event))
        if prior is not None:
            if prior.response["command"] != signature:
                raise AccessError(409, "EVENT_CONFLICT", "The event was already used.")
            return view(row)
        if row.revision != data.revision:
            raise AccessError(409, "PROGRESS_CHANGED", "Reload the saved lesson state.")
        state = deepcopy(row.visual_plan)
        previous = state["scene"]
        scene = (load("content/lesson.json")["scenes"][previous]["id"] if previous < 5 else "complete")
        entries = activity_events(db, ActivityAttempt, row)
        interests = get_profile(db, student).interests if data.command == "restart" else []
        details = transition(state, data, entries, interests)
        now = datetime.now(UTC)
        item = details.pop("itemId", scene)
        db.add(ActivityAttempt(
            school_id=row.school_id, progress_id=row.id, event_id=data.event, activity="ll01-language",
            item=item, correct=details.pop("correct", None), created_at=now,
            response={"schemaVersion": 2, "command": signature, "curriculumVersion": VERSION, "lessonId": LESSON,
                      "worldId": WORLD, "sceneId": scene, "sentenceId": state["sentence"], "run": state["run"],
                      "activityType": "teaching", "independent": False, "hintCount": 0,
                      "attemptNumber": 1 + sum(entry.item == item for entry in entries),
                      "responseDurationMs": max(0, int((now - datetime.fromisoformat(state["openedAt"])).total_seconds() * 1000)),
                      **details},
        ))
        state["openedAt"] = now.isoformat()
        row.visual_plan = state
        row.revision += 1
        row.updated_at = now
        row.scene = load("content/lesson.json")["scenes"][state["scene"]]["id"] if state["scene"] < 5 else "complete"
        if not row.completed and state["scene"] == 5:
            row.completed = True
            record_station_completion(db, student, row.lesson)
        return view(row)
