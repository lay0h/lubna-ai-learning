"""Local, authenticated LL-04 next-word exploration and T03 evidence."""

import hashlib
import json
import re
import unicodedata
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from secrets import token_urlsafe
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.language_lab import LL04_VERSION, RANDOM, router
from app.api.language_library import books
from app.api.language_library import run_station
from app.services.access_errors import AccessError

LESSON = "prediction"
VERSION = LL04_VERSION
ACTIVITY = "ll04-simple-reply"
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-04/LABNA_LL04_Simple_Reply_Pack"
LL02_PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-02/LABNA_LL02_Integration_Pack"
WORLD = "language_lab"
POSITION = 3
END = "<END>"
TOKEN_RE = re.compile(r"[\u0621-\u063A\u0641-\u064A]+")
STRANDS = ("build_reply", "patterns_context", "not_always_true")


@lru_cache
def load(file):
    return json.loads((PACK / file).read_text(encoding="utf-8"))


@lru_cache
def corpus_sha256():
    actual = hashlib.sha256((LL02_PACK / "content/books.json").read_bytes()).hexdigest()
    expected = load("content/prediction_policy.json")["source_sha256"]
    if actual != expected:
        raise AccessError(503, "CURRICULUM_VERSION_UNAVAILABLE", "The approved library version could not be verified.")
    return actual


def words(text: str) -> list[str]:
    return TOKEN_RE.findall(unicodedata.normalize("NFC", text))


def conditional_counts(sentence_rows, history: str, order: int = 1) -> list[dict]:
    """Count exact continuations inside each source sentence; never bridge rows."""
    if order not in {1, 2}:
        return []
    context = words(history)
    if len(context) != order:
        return []
    counts: Counter[str] = Counter()
    sources: dict[str, list[str]] = defaultdict(list)
    for sentence_id, text in sentence_rows:
        tokens = words(text) + [END]
        for index in range(len(tokens) - order):
            if tokens[index:index + order] == context:
                candidate = tokens[index + order]
                counts[candidate] += 1
                sources[candidate].append(sentence_id)
    total = sum(counts.values())
    return [
        {"word": word, "count": count, "probability": count / total,
         "sentenceIds": sources[word]}
        for word, count in sorted(counts.items(), key=lambda pair: (-pair[1], pair[0]))
    ]


def distribution(book_id: str, history: str, order: int = 1) -> list[dict]:
    if book_id not in books():
        return []
    return conditional_counts(
        ((sentence["id"], sentence["text"]) for sentence in books()[book_id]["sentences"]),
        history, order,
    )


def initial_state(run: int = 1) -> dict:
    cfg = load("content/simple_experience.json")
    book_id = cfg["frequency_demo"]["book_id"]
    history = cfg["frequency_demo"]["history"]
    return {
        "run": run,
        "index": 0,
        "guessRound": 0,
        "guesses": [None, None, None],
        "selectedBook": book_id,
        "countsByBook": {book_id: distribution(book_id, history, 1)},
        "replyTokens": words(cfg["reply_demo"]["initial_fragment"]),
        "replyWordsAdded": 0,
        "replyStop": None,
        "replyRun": 1,
        "assessment": [],
        "question": 0,
        "reviewNeeded": False,
    }


def _candidate_view(row: dict) -> dict:
    highest = max((item["count"] for item in row["countsByBook"].get(row["selectedBook"], [])), default=0)
    return {
        "word": row["word"],
        "strength": row["count"] / highest if highest else 0,
        "accessibleDescription": (
            "ظهرت أكثر في أمثلة هذا الكتاب" if row["count"] == highest
            else "ظهرت أقل في أمثلة هذا الكتاب"
        ),
    }


def public(progress):
    state = progress.visual_plan
    lesson = load("content/lesson.json")
    index = state["index"]
    result = {
        "experience": "ll04-reply",
        "version": VERSION,
        "index": index,
        "revision": progress.revision,
        "complete": index >= len(lesson["steps"]),
        "mastery": None,
        "closing": "حلو! شفنا كيف نقدر نكمّل الكلام خطوة خطوة، وممكن تطلع تكملات ثانية بعد.",
        "steps": [{key: step[key] for key in ("id", "title", "dialogue")} for step in lesson["steps"]],
    }
    if index == 0:
        cfg = load("content/simple_experience.json")["guess_rounds"][state["guessRound"]]
        candidates = distribution(cfg["book_id"], cfg["seed"], 1)
        options = [row["word"] for row in candidates if row["word"] != END][:3]
        result.update(
            roundNumber=state["guessRound"] + 1,
            roundCount=len(cfg_rounds := load("content/simple_experience.json")["guess_rounds"]),
            bookTitle=books()[cfg["book_id"]]["title_ar"],
            seed=cfg["seed"],
            options=options,
            selected=state["guesses"][state["guessRound"]],
            ready=all(state["guesses"]),
            canRoundNext=bool(state["guesses"][state["guessRound"]]) and state["guessRound"] < len(cfg_rounds) - 1,
        )
    elif index == 1:
        book_id = state["selectedBook"]
        rows = state["countsByBook"].get(book_id, [])
        highest = max((row["count"] for row in rows), default=0)
        bars = [{
            "word": row["word"],
            "strength": row["count"] / highest if highest else 0,
            "accessibleDescription": "ظهرت أكثر في أمثلة هذا الكتاب" if row["count"] == highest
            else "ظهرت أقل في أمثلة هذا الكتاب",
        } for row in rows if row["word"] != END]
        result.update(
            selectedBook=book_id,
            books=[{"id": key, "title": value["title_ar"]} for key, value in books().items()
                   if key in {"sports", "space"}],
            history=load("content/simple_experience.json")["frequency_demo"]["history"],
            bars=bars,
            ready=bool(bars),
        )
    elif index == 2:
        reply = load("content/simple_experience.json")["reply_demo"]
        stop_copy = {
            "end": "شفنا نهاية جملة في أمثلتنا، فوقفنا هنا.",
            "no_match": "ما لقينا تكملة لهالكلمتين في كتاب البحر، فوقفنا بدون ما نخمن.",
            "limit": "وصلنا لنهاية هذي التجربة القصيرة.",
        }
        result.update(
            questionText=reply["question_ar"],
            initialFragment=reply["initial_fragment"],
            replyTokens=state["replyTokens"],
            stopReason=state["replyStop"],
            stopMessage=stop_copy.get(state["replyStop"]),
            ready=state["replyStop"] is not None,
            canContinue=state["replyStop"] is None,
        )
    elif index == 3:
        result["reviewNeeded"] = state["reviewNeeded"] or not state["assessment"]
        if state["assessment"]:
            item = state["assessment"][state["question"]]
            result["question"] = {
                "number": state["question"] + 1,
                "total": len(state["assessment"]),
                "prompt": item["prompt_ar"],
                "options": [{"id": option["opaque"], "text": option["text_ar"]}
                            for option in item["options"]],
            }
    return result


class ReplyCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "next", "back", "guess", "round-next", "switch-book",
                     "reply-next", "reply-reset", "answer", "restart"]
    value: Annotated[str, Field(max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def value_matches_command(self):
        if (self.value is not None) != (self.command in {"guess", "switch-book", "answer"}):
            raise ValueError("Use only choices shown in this activity.")
        return self


def assign(entries):
    overlay = load("server-review/simple_overlay.protected.json")["assessment"]
    bank = {item["id"]: item for item in load("server-review/question_bank.draft.json")}
    keys = load("server-review/answer_key.protected.json")
    if set(keys) != set(bank):
        raise AccessError(503, "ASSESSMENT_UNAVAILABLE", "The challenge bank could not be verified.")
    exposed = {item for entry in entries for item in entry.response.get("assignedItems", [])}
    assigned = []
    for strand in overlay["strands"]:
        eligible = [item for item in strand["eligible_item_ids"] if item not in exposed and item in bank]
        if not eligible:
            return []
        item = bank[RANDOM.choice(eligible)]
        options = [{"id": option["id"], "text_ar": option["text_ar"], "opaque": token_urlsafe(12)}
                   for option in item["options"]]
        RANDOM.shuffle(options)
        assigned.append({
            "id": item["id"],
            "strandId": strand["id"],
            "objectiveId": item["objective"],
            "prompt_ar": item["prompt_ar"],
            "options": options,
        })
    return assigned


def transition(state, data, entries):
    index, command, value = state["index"], data.command, data.value
    details = {"activityType": "teaching", "independent": False, "assistance": [], "hintCount": 0}
    cfg = load("content/simple_experience.json")
    policy = load("content/prediction_policy.json")
    corpus = corpus_sha256()

    if command == "guess" and index == 0:
        round_cfg = cfg["guess_rounds"][state["guessRound"]]
        candidates = distribution(round_cfg["book_id"], round_cfg["seed"], 1)
        available = [row for row in candidates if row["word"] != END][:3]
        if value not in {row["word"] for row in available}:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "اختر تكملة من الخيارات الظاهرة.")
        state["guesses"][state["guessRound"]] = value
        details.update(
            itemId=f"ll04-guess-round-{state['guessRound'] + 1}", objectiveId="next_word", answer=value,
            correct=None, activityType="practice", bookId=round_cfg["book_id"], seed=round_cfg["seed"],
            selectedCandidate=value, candidateCounts=[{"word": row["word"], "count": row["count"],
                                                       "probability": row["probability"]} for row in candidates],
            sentenceIds=next(row["sentenceIds"] for row in candidates if row["word"] == value),
            corpusId=policy["source_version"], corpusSha256=corpus,
        )
    elif command == "round-next" and index == 0 and state["guesses"][state["guessRound"]] and state["guessRound"] < 2:
        state["guessRound"] += 1
        details.update(itemId=f"ll04-guess-round-{state['guessRound']}", activityType="teaching",
                       bookId=cfg["guess_rounds"][state["guessRound"]]["book_id"],
                       seed=cfg["guess_rounds"][state["guessRound"]]["seed"], corpusId=policy["source_version"],
                       corpusSha256=corpus)
    elif command == "switch-book" and index == 1 and value in {"sports", "space"}:
        demo = cfg["frequency_demo"]
        rows = distribution(value, demo["history"], demo["order"])
        state["selectedBook"] = value
        state["countsByBook"][value] = rows
        details.update(itemId="ll04-frequency-book", activityType="practice", bookId=value,
                       context=demo["history"], conditionalOrder=demo["order"],
                       candidateCounts=[{"word": row["word"], "count": row["count"],
                                         "probability": row["probability"]} for row in rows],
                       corpusId=policy["source_version"], corpusSha256=corpus)
    elif command == "reply-next" and index == 2 and state["replyStop"] is None:
        reply = cfg["reply_demo"]
        history = " ".join(state["replyTokens"][-reply["order"]:])
        candidates = distribution(reply["book_id"], history, reply["order"])
        if not candidates:
            state["replyStop"] = "no_match"
            selected = None
            sentence_ids = []
        elif candidates[0]["word"] == END:
            state["replyStop"] = "end"
            selected = END
            sentence_ids = candidates[0]["sentenceIds"]
        else:
            selected = candidates[0]["word"]
            sentence_ids = candidates[0]["sentenceIds"]
            state["replyTokens"].append(selected)
            state["replyWordsAdded"] += 1
            if state["replyWordsAdded"] >= reply["limit_new_words"]:
                state["replyStop"] = "limit"
        item_id = f"ll04-reply-demo-{state['replyRun']}"
        details.update(
            itemId=item_id, objectiveId="next_word", activityType="practice", bookId=reply["book_id"],
            context=history, conditionalOrder=reply["order"], selectedCandidate=selected,
            candidateCounts=[{"word": row["word"], "count": row["count"],
                              "probability": row["probability"]} for row in candidates],
            sentenceIds=sentence_ids, stopReason=state["replyStop"],
            corpusId=policy["source_version"], corpusSha256=corpus,
        )
    elif command == "reply-reset" and index == 2:
        state["replyRun"] += 1
        state["replyTokens"] = words(cfg["reply_demo"]["initial_fragment"])
        state["replyWordsAdded"] = 0
        state["replyStop"] = None
        details.update(itemId=f"ll04-reply-demo-{state['replyRun']}", activityType="practice",
                       bookId=cfg["reply_demo"]["book_id"],
                       context=cfg["reply_demo"]["initial_fragment"], corpusId=policy["source_version"],
                       corpusSha256=corpus)
    elif command == "next" and (
        (index == 0 and all(state["guesses"]))
        or (index == 1 and bool(state["countsByBook"].get(state["selectedBook"])))
        or (index == 2 and state["replyStop"] is not None)
    ):
        state["index"] += 1
        details.update(itemId=f"ll04-step-{index + 1}", activityType="teaching", stepCompleted=index + 1)
        if index == 2 and not state["assessment"]:
            state["assessment"] = assign(entries)
            state["reviewNeeded"] = not state["assessment"]
            details["assignedItems"] = [item["id"] for item in state["assessment"]]
            details["assessmentStatus"] = "assigned" if state["assessment"] else "fresh_inventory_exhausted"
    elif command == "back" and 0 < index < 4:
        state["index"] -= 1
        details.update(itemId=f"ll04-step-{state['index'] + 1}", activityType="teaching", navigatedBack=True)
    elif command == "answer" and index == 3 and state["assessment"]:
        item = state["assessment"][state["question"]]
        option = next((option for option in item["options"] if option["opaque"] == value), None)
        if option is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "اختر إجابة من السؤال الظاهر.")
        key = load("server-review/answer_key.protected.json")[item["id"]]
        correct = option["id"] == key
        details.update(
            itemId=item["id"], objectiveId=item["objectiveId"], strandId=item["strandId"],
            questionVersion=VERSION, activityType="independent-assessment", independent=True,
            answer=option["id"], correct=correct, assistance=[], hintCount=0,
        )
        state["question"] += 1
        if state["question"] == len(state["assessment"]):
            state["index"] = 4
    elif command == "restart" and index >= 4:
        state.update(initial_state(state["run"] + 1))
        details.update(itemId=f"ll04-run-{state['run']}", activityType="teaching", restarted=True)
    else:
        raise AccessError(409, "INVALID_TRANSITION", "كمّل الخطوة الحالية قبل الانتقال.")
    return details


def evidence_context(state, scene):
    activity_type = "independent-assessment" if scene == "assessment" else (
        "practice" if scene in {"guess", "counts", "generate"} else "teaching"
    )
    return {
        "activityType": activity_type,
        "independent": False,
        "hintCount": 0,
        "curriculumVersion": VERSION,
        "corpusId": load("content/prediction_policy.json")["source_version"],
        "corpusSha256": corpus_sha256(),
        "selectedBook": state["selectedBook"],
        "generationContext": state["replyTokens"][-2:],
        "replyStopReason": state["replyStop"],
    }


@router.post("/prediction")
def run(data: ReplyCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    corpus_sha256()
    lesson = load("content/lesson.json")
    return run_station(
        data, school_slug, token, db, lesson=LESSON, version=VERSION, activity=ACTIVITY,
        position=POSITION, steps=lesson["steps"], fresh_state=initial_state,
        transition=transition, public=public, evidence_context=evidence_context,
    )
