"""Deterministic LL-03 demonstrations and protected assessment."""

import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.language_lab import router
from app.api.language_library import assign, books, run_station
from app.services.access_errors import AccessError

LESSON = "context"
VERSION = "1.0.0-draft.ll03.context.1"
PACK = Path(__file__).resolve().parents[3] / "curriculum/drafts/ll-03/LABNA_LL03_Integration_Pack"
STRANDS = ("meaning", "clue", "change", "clarify")
VALUES = {"inspect", "card", "example", "clue", "predict", "switch", "clarify", "answer"}


@lru_cache
def load(name):
    return json.loads((PACK / name).read_text(encoding="utf8"))


@lru_cache
def cards():
    return {card["id"]: card for card in load("content/context_cards.json")["cards"]}


def source(example):
    if "book_id" not in example:
        return example["sentence_ar"]
    book = books()[example["book_id"]]
    sentence = next(row for row in book["sentences"] if row["id"] == example["source_sentence_id"])
    if sentence["text"] != example["sentence_ar"]:
        raise AccessError(409, "CONTENT_VERSION_MISMATCH", "The pinned library sentence has changed.")
    return sentence["text"]


def spans(example):
    # Stable offsets are based on the original sentence in this pinned content version.
    text = source(example)
    authored = {match.span() for clue in example["clues_ar"]
                for match in re.finditer(r"(?<!\w)" + re.escape(clue) + r"(?!\w)", text)}
    offsets = authored | {match.span() for match in re.finditer(r"[^\W\d_]+", text)
                          if not any(start < match.end() and match.start() < end for start, end in authored)}
    result = []
    position = 0
    for start, end in sorted(offsets):
        if start > position:
            result.append({"text": text[position:start]})
        result.append({"id": f"{example['id']}:{start}:{end}", "text": text[start:end],
                       "authored": (start, end) in authored})
        position = end
    if position < len(text):
        result.append({"text": text[position:]})
    return result


def project(example, card, reveal=False):
    result = {"id": example["id"], "sentence": source(example)}
    if "book_id" in example:
        book = books()[example["book_id"]]
        result.update(bookId=book["id"], bookTitle=book["title_ar"], sourceId=example["source_sentence_id"])
    if reveal:
        result["meaning"] = next(item["text_ar"] for item in card["meanings"] if item["id"] == example["meaning_id"])
    return result


def fresh(run):
    return {"run": run, "index": 0, "card": "ll03-star", "example": 0, "inspected": [], "clue": None,
            "feedback": None, "hints": 0, "totalHints": 0, "prediction": None, "switched": False, "clarification": None,
            "assessment": [], "question": 0}


def view(row):
    state = row.visual_plan
    index = state["index"]
    lesson = load("content/lesson.json")
    result = {"kind": "context", "revision": row.revision, "index": index, "steps": lesson["steps"], "closing": lesson["closing_ar"],
              "complete": index == 5, "mastery": None}
    if index < 4:
        card = cards()[state["card"]]
        result["word"] = card["word"]
        if index:
            result.update(choices=[{"id": key, "word": value["word"]} for key, value in cards().items()],
                          card=state["card"])
        if index == 0:
            result["examples"] = [project(example, card, example["id"] in state["inspected"])
                                  for example in card["examples"]]
            result["ready"] = len(state["inspected"]) == 2
        if index == 1:
            result["examples"] = [project(example, card) for example in card["examples"]]
            example = card["examples"][state["example"]]
            result.update(active=example["id"], spans=[{k: v for k, v in span.items() if k != "authored"}
                                                       for span in spans(example)],
                          selectedClue=state["clue"], feedback=state["feedback"],
                          hinted=bool(state["hints"]), ready=state["clue"] is not None)
        if index == 2:
            result.update(examples=[project(example, card, state["switched"]) for example in card["examples"]],
                          active=card["examples"][state["example"]]["id"], prediction=state["prediction"],
                          switched=state["switched"], ready=state["switched"], bridge=lesson["bridge_ar"])
        if index == 3:
            choice = state["clarification"]
            result.update(ambiguous=card["ambiguous_ar"], clarification=choice, ready=choice is not None)
            if choice:
                result.update(questionText=card["clarifying_question_ar"],
                              examples=[project(example, card, True) for example in card["examples"]])
    if index == 4:
        result["reviewNeeded"] = not state["assessment"]
        if state["assessment"]:
            item = state["assessment"][state["question"]]
            result["question"] = {"number": state["question"] + 1, "prompt": item["prompt_ar"],
                                  "options": [{"id": opt["opaque"], "text": opt["text_ar"]} for opt in item["options"]]}
    return result


class ContextCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "next", "back", "inspect", "card", "example", "clue", "hint",
                     "predict", "switch", "clarify", "answer", "restart"]
    value: Annotated[str, Field(max_length=64)] | None = None
    event: UUID | None = None
    revision: Annotated[StrictInt, Field(ge=1)] | None = None

    @model_validator(mode="after")
    def validate_value(self):
        if (self.value is not None) != (self.command in VALUES):
            raise ValueError("Choose a supplied activity option.")
        return self


def step(state, data, entries):
    index, command, value = state["index"], data.command, data.value
    card = cards()[state["card"]]
    example = card["examples"][state["example"]]
    example_ids = [row["id"] for row in card["examples"]]
    details = {}
    if command == "inspect" and index == 0 and value in example_ids:
        state["inspected"] = list(dict.fromkeys([*state["inspected"], value]))
        shown = card["examples"][example_ids.index(value)]
        details.update(exampleId=value, bookId=shown["book_id"], sourceSentenceId=shown["source_sentence_id"],
                       selectedMeaningId=shown["meaning_id"])
    elif command == "card" and 0 < index < 4 and value in cards():
        state.update(card=value, example=0, clue=None, feedback=None, hints=0, prediction=None,
                     switched=False, clarification=None)
    elif command == "example" and index == 1 and value in example_ids:
        state.update(example=example_ids.index(value), clue=None, feedback=None, hints=0)
    elif command == "clue" and index == 1:
        selected = next((item for item in spans(example) if item.get("id") == value), None)
        if selected is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose a span from the shown sentence.")
        state.update(clue=value, feedback="authored" if selected["authored"] else "reflect")
        details.update(itemId=example["id"], clueId=value, objectiveId="clue",
                       assistance=["authored_hint"] if state["hints"] else [],
                       authoredMatch=selected["authored"])
    elif command == "hint" and index == 1 and not state["hints"]:
        state["hints"] += 1
        state["totalHints"] += 1
        details["assistance"] = ["authored_hint"]
    elif command == "predict" and index == 2 and value in {"same", "different", "unsure"}:
        state.update(prediction=value, switched=False)
    elif command == "switch" and index == 2 and state["prediction"] and value in example_ids and value != example["id"]:
        state.update(example=example_ids.index(value), switched=True)
        details["selectedMeaningId"] = card["examples"][state["example"]]["meaning_id"]
    elif command == "clarify" and index == 3 and value in {"ask", "guess"}:
        state["clarification"] = value
    elif command == "next" and ((index == 0 and len(state["inspected"]) == 2)
                                or (index == 1 and state["clue"]) or (index == 2 and state["switched"])
                                or (index == 3 and state["clarification"])):
        state["index"] += 1
        state["example"] = 0
        if index == 3:
            state["assessment"] = assign(entries, load("server-review/question_bank.draft.json"), STRANDS)
            details["assignedItems"] = [item["id"] for item in state["assessment"]]
    elif command == "back" and 0 < index < 4:
        state.update(index=index - 1, example=0, clue=None, feedback=None, hints=0)
        if index == 1:
            state["card"] = "ll03-star"
    elif command == "answer" and index == 4 and state["assessment"]:
        item = state["assessment"][state["question"]]
        opt = next((opt for opt in item["options"] if opt["opaque"] == value), None)
        if opt is None:
            raise AccessError(422, "INVALID_ACTIVITY_RESPONSE", "Choose from the active question.")
        correct = load("server-review/answer_key.protected.json")[item["id"]] == opt["id"]
        details.update(itemId=item["id"], objectiveId=item["objective"], questionVersion=VERSION,
                       activityType="independent-assessment", independent=True, answer=opt["id"],
                       correct=correct, hintCount=0)
        state["question"] += 1
        if state["question"] == len(STRANDS):
            state["index"] = 5
    elif command == "restart" and index == 5:
        state.update(fresh(state["run"] + 1))
    else:
        raise AccessError(409, "INVALID_TRANSITION", "Finish the current context activity first.")
    return details


def evidence_context(state, scene):
    example = cards()[state["card"]]["examples"][state["example"]]
    return {"cardId": state["card"], "exampleId": example["id"],
            "bookId": example.get("book_id"), "sourceSentenceId": example.get("source_sentence_id"),
            "scenarioVersion": load("content/context_cards.json")["version"], "prediction": state["prediction"],
            "clarification": state["clarification"], "hintCount": state["hints"],
            "activityType": "teaching" if scene == "same_word" else "practice"}


@router.post("/context")
def run(data: ContextCommand, school_slug: SchoolSlug, token: SessionToken, db: Database):
    return run_station(data, school_slug, token, db, lesson=LESSON, version=VERSION,
                       activity="ll03-context", position=2, steps=load("content/lesson.json")["steps"],
                       fresh_state=fresh, transition=step, public=view, evidence_context=evidence_context)
