"""Development-only Discovery lesson player. Writes no learning evidence."""

from copy import deepcopy
from base64 import b64encode
from functools import lru_cache
from itertools import combinations
from pathlib import Path
import importlib.util
import json
import random
from threading import Lock
from typing import Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.services.access_errors import AccessError
from app.services.profiles import get_profile

router = APIRouter(prefix="/v1/schools/{school_slug}/learning/discovery-preview/v1")
ROOT = Path(__file__).resolve().parents[3] / "curriculum" / "drafts"
STAGES = ("ai-around-me", "human-vs-ai", "responsible-ai", "explorer-challenge")
DA01_VISUAL = "1.1.0-draft.da01.visual.1"
DA02_VISUAL = "1.1.0-draft.da02.visual.1"
DA03_VISUAL = "1.1.0-draft.da03.visual.1"
DA04_VISUAL = "1.1.0-draft.da04.visual.1"
INTERESTS = {"art_design": "art", "science": "science", "nature": "nature", "space": "space",
             "robotics": "robot", "stories": "stories", "sports": "sports", "puzzles": "puzzles"}


def read(folder, path):
    return json.loads((folder / path).read_text(encoding="utf-8"))


def fail(code, title, status=409):
    raise AccessError(status, code, title)


def question(row, key, phase, rng):
    options = [{"id": str(UUID(int=rng.getrandbits(128))), "label": opt["textAr"]} for opt in row["options"]]
    correct = next(new["id"] for old, new in zip(row["options"], options, strict=True)
                   if old["id"] == key["correctOptionId"])
    sources = {new["id"]: old["id"] for old, new in zip(row["options"], options, strict=True)}
    rng.shuffle(options)
    result = dict(id=row["id"], text=row["promptAr"], options=options, correct=correct, phase=phase,
                  visual=row.get("visualDirectionAr") if phase == "practice" else None, optionSources=sources,
                  concept=key.get("conceptId"))
    if phase == "formative":
        result["feedback"] = key.get("hintAr") or key.get("explanationAr")
        result["concepts"] = row.get("conceptIds", [])
    if phase == "synthesis":
        reasons = [{"id": str(UUID(int=rng.getrandbits(128))), "label": opt["textAr"]} for opt in row["reasonOptions"]]
        result["reasonCorrect"] = next(new["id"] for old, new in zip(row["reasonOptions"], reasons, strict=True)
                                       if old["id"] == key["correctReasonOptionId"])
        result["reasonSources"] = {new["id"]: old["id"] for old, new in zip(row["reasonOptions"], reasons, strict=True)}
        rng.shuffle(reasons)
        result.update(reasonOptions=reasons, reasonPrompt=row["reasonPromptAr"], strand=key["primaryStrand"],
                      subskill=key["subskillId"])
    if phase == "practice":
        result["practiceFeedback"] = key.get("incorrectFeedbackAr") or key.get("explanationAr")
    return result


def matched(row, tags):
    return bool(set(row["interestTags"]) & tags)


def da02_plan(rows, keys, tags, rng, seen=()):
    """Exact search across the requested 5/2/1 mix, with randomized deterministic ordering."""
    bands = ("introductory", "intermediate", "advanced")
    groups = [[r for r in rows if r["kind"] == "situation" and r["difficulty"] == band] for band in bands]
    who = [r for r in rows if r["kind"] == "who-can" and r["difficulty"] == "introductory"]
    for group in [who, *groups]:
        rng.shuffle(group)
        group.sort(key=lambda row: (row["id"] in seen, not matched(row, tags)))
    concepts = {concept for row in rows for concept in row["conceptIds"]}
    for people in combinations(who, 4):
        used = sum(matched(row, tags) for row in people)
        if used > 4 or len({keys[r["id"]]["answerCategory"] for r in people}) != 3:
            continue
        found = {c for r in people for c in r["conceptIds"]}
        for a in groups[0]:
            for b, c in combinations(groups[1], 2):
                for d in groups[2]:
                    rest = (a, b, c, d)
                    if (used + sum(matched(r, tags) for r in rest) <= 4
                            and found | {x for r in rest for x in r["conceptIds"]} == concepts
                            and len({r["scenarioGroup"] for r in (*people, *rest)}) >= 4):
                        return [*people, *rest]
    fail("DISCOVERY_INSUFFICIENT", "No plan satisfies the authored constraints.")


def balanced(rows, concepts, tags, cap, rng, seen=()):
    selected = []
    for concept in concepts:
        pool = [r for r in rows if r["conceptIds"] == [concept]]
        rng.shuffle(pool)
        # Prefer a matching item when the cap permits, preserving room for future concepts.
        pool.sort(key=lambda r: (r["id"] in seen, not matched(r, tags) if cap else matched(r, tags)))
        for _ in range(2):
            item = next((r for r in pool if cap or not matched(r, tags)), None)
            if item is None:
                fail("DISCOVERY_INSUFFICIENT", "No eligible scenario for a required concept.")
            pool.remove(item)
            selected.append(item)
            cap -= matched(item, tags)
    return selected


@lru_cache(maxsize=1)
def da01():
    spec = importlib.util.spec_from_file_location("discovery_da01_content", ROOT / "build_content.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, module.validate(module.load(ROOT / "da-01"))


def import_bank(folder, bank, keys):
    return read(folder, f"content/{bank}.json")["items"], {
        row["itemId"]: row for row in read(folder, f"server-review/{keys}.json")["items"]
    }


@lru_cache(maxsize=1)
def explorer_overlay():
    folder = ROOT / "da-04" / "short-visual"
    return (read(folder, "visual-challenge.draft.json"),
            {row["itemId"]: row for row in read(folder, "server-review/copy-overrides.draft.json")["items"]})


@lru_cache(maxsize=6)
def explorer_image(path):
    folder = ROOT / "da-04" / "short-visual" / "images"
    # Callers supply the server-authored path of the assigned item only.
    return "data:image/png;base64," + b64encode((folder / Path(path).name).read_bytes()).decode("ascii")


def compile_visual_da01(seed):
    rng = random.Random(seed)
    folder = ROOT / "da-01" / "short-visual"
    content = read(folder, "visual-lesson.draft.json")
    keys = read(folder, "server-review/keys.draft.json")
    practice_keys = {row["id"]: row for row in keys["practice"]}
    assessment_keys = {row["id"]: row for row in keys["assessment"]}
    cards = []
    for item in content["practice"]["items"]:
        key = practice_keys[item["id"]]
        cards.append({"id": f"{rng.getrandbits(32):08x}", "sourceId": item["id"], "image": item["image"],
                      "text": item["text"], "expected": key["classification"] == "ai", "feedback": key["feedback"]})
    rng.shuffle(cards)
    if len({card["id"] for card in cards}) != len(cards):
        return compile_visual_da01(f"{seed}-next")
    steps = [
        {"phase": "visual-intro", "text": [content["intro"].split(" ودّك", 1)[0],
                                           "ودّك" + content["intro"].split(" ودّك", 1)[1]]},
        {"phase": "visual-discover", "text": "شفت الفرق؟ " + content["transition"], "pairs": content["teaching_pairs"]},
        {"phase": "visual-practice", "text": content["practice"]["instruction"], "cards": cards},
    ]
    for item in content["assessment"]["items"]:
        category = assessment_keys[item["id"]]["classification"]
        row = {"id": item["id"], "promptAr": item["text"], "options": [
            {"id": "ai", "textAr": "يستخدم الذكاء الاصطناعي"},
            {"id": "not_ai", "textAr": "ما يستخدم الذكاء الاصطناعي"},
        ]}
        step = question(row, {"correctOptionId": category}, "visual-assessment", rng)
        step["image"] = item.get("image")
        steps.append(step)
    return dict(title="الذكاء الاصطناعي حولي", version=DA01_VISUAL, steps=steps,
                index=0, revision=1, events={}, answers={}, fallbacks={})


def compile_visual_da02(seed, interests, source="profile"):
    rng = random.Random(seed)
    folder = ROOT / "da-02" / "short-visual"
    content = read(folder, "lesson.json")
    keys = read(folder, "keys.json")
    labels = {"human": "إنسان", "ai": "ذكاء اصطناعي", "both": "الاثنين"}
    examples = content["interests"]
    eligible = [key for key in dict.fromkeys(interests) if key in examples]
    # Let learners try any authored interest, including one different from onboarding.
    # This is activity-local; it never writes to the saved student profile.
    choices = list(examples)
    steps = [
        {"phase": "human-comparisons", "comparisons": content["comparisons"], "text": ""},
        {"phase": "human-interests", "text": "اختَر اهتمام وشوف كيف يطلع اقتراح.",
         "options": [{"id": key, "label": examples[key][0]} for key in choices],
         "examples": {key: examples[key][1] for key in choices}, "interestSource": source if eligible else "activity"},
    ]
    practice = []
    for item in content["practice"]:
        correct, feedback = keys["practice"][item["id"]]
        options = [{"id": f"{rng.getrandbits(64):016x}", "label": label} for label in labels.values()]
        option = options[list(labels).index(correct)]["id"]
        practice.append({**item, "options": options, "correct": option, "feedback": feedback,
                         "optionSources": {value["id"]: key for key, value in zip(labels, options, strict=True)}})
    steps.append({"phase": "human-practice", "text": "مين يقدر يسوي هالشي؟", "cards": practice})
    for number, item in enumerate(content["assessment"], 1):
        row = {"id": item["id"], "promptAr": item["text"],
               "options": [{"id": key, "textAr": label} for key, label in labels.items()]}
        step = question(row, {"correctOptionId": keys["assessment"][item["id"]]}, "human-assessment", rng)
        steps.append({**step, "number": number, "image": item.get("image")})
    return dict(title=content["title"], version=content["version"], steps=steps,
                index=0, revision=1, events={}, answers={}, fallbacks={})


def compile_visual_da03(seed):
    rng = random.Random(seed)
    folder = ROOT / "da-03" / "short-visual"
    content = read(folder, "visual-lesson.draft.json")
    keys = read(folder, "server-review/keys.draft.json")
    steps = [
        {"phase": "safety-intro", "text": content["intro"], "buttonLabel": content["introButton"]},
        {"phase": "safety-discover", "text": "", "pairs": content["teaching_pairs"]},
    ]
    cards = []
    for item in content["practice"]["items"]:
        key = keys["practice"][item["id"]]
        options = [{"id": f"{rng.getrandbits(64):016x}", "label": opt["text"]} for opt in item["options"]]
        correct = next(new["id"] for old, new in zip(item["options"], options, strict=True)
                       if old["id"] == key["correctOptionId"])
        sources = {new["id"]: old["id"] for old, new in zip(item["options"], options, strict=True)}
        rng.shuffle(options)
        cards.append({**item, "options": options, "correct": correct, "feedback": key["rationaleAr"],
                      "optionSources": sources})
    steps.append({"phase": "safety-practice", "text": content["practice"]["instruction"],
                  "cards": cards, "closing": content["closing"]})
    for number, item in enumerate(content["assessment"]["items"], 1):
        key = keys["assessment"][item["id"]]
        row = {"id": item["id"], "promptAr": item["text"],
               "options": [{"id": opt["id"], "textAr": opt["text"]} for opt in item["options"]]}
        step = question(row, key, "safety-assessment", rng)
        steps.append({**step, "number": number, "image": item.get("image"), "title": item["title"],
                      "instruction": content["assessment"]["instruction"], "concept": key["conceptId"]})
    return dict(title=content["titleAr"], version=content["version"], steps=steps,
                index=0, revision=1, events={}, answers={}, fallbacks={})


def compile_plan(stage, interests, seed, exposed=(), targets=None, seen=()):
    rng = random.Random(seed)
    tags = {INTERESTS[key] for key in interests}
    number = STAGES.index(stage) + 1
    folder = ROOT / f"da-{number:02}"
    steps = []
    fallbacks = {}
    if number == 1:
        author, (lesson, scenes, _, mis, bank, assessments) = da01()
        title, version = "الذكاء الاصطناعي حولي", lesson["contentVersion"]
        steps.append({"phase": "learn", "text": lesson["introduction"]})
        for scene in scenes:
            steps.append(dict(phase="learn", title=scene["context"], sceneId=scene["id"], visual=scene["visual"],
                              text=[scene["aiDialogue"], scene["fixedDialogue"], scene["synthesis"]]))
        steps.append({"phase": "self-check", "text": [], "options": [
            {"id": id_, "label": label} for id_, label in lesson["understandingChoices"].items()]})
        for index, phase in enumerate(("formative", "mastery")):
            if phase == "mastery":
                pinned = author.select_practice(lesson, bank, interests, seed)
                for idx, (item, answer) in enumerate(author.resume_practice(lesson, bank, pinned)):
                    row = dict(id=f"practice-{idx}", promptAr=item["prompt"], options=[
                        {"id": opt["id"], "textAr": opt["label"]} for opt in item["options"]])
                    q = question(row, {"correctOptionId": answer}, "practice", rng)
                    q["text"] = "\n".join([*(entry["scenario"] for entry in item["items"]), q["text"]])
                    steps.append(q)
            for row in assessments[index][:2] if phase == "formative" else assessments[index]:
                adapted = dict(id=row["id"], promptAr=row["prompt"], conceptIds=[row["misconception"]] if phase == "formative" else [],
                               options=[{"id": o["id"], "textAr": o["label"]} for o in row["options"]])
                steps.append(question(adapted, {"correctOptionId": row["correct"]}, phase, rng))
        fallbacks = {row["id"]: row["fallback"] for row in mis}
    else:
        lesson = read(folder, "content/lesson.json")
        title, version = lesson["titleAr"], lesson["version"]
        if targets is None:
            steps.append({"phase": "learn", "text": [lesson["openingAr"]]})
        if number == 4:
            visual_copy, overrides = explorer_overlay()
            version = visual_copy["version"]
            title = visual_copy["titleAr"]
            if steps:
                steps[0].update(text=[visual_copy["introAr"]], explorerButton=visual_copy["startButtonAr"])
            rows, keys = import_bank(folder, "assessment-bank", "assessment-keys")
            if targets is None:
                targets = [(strand["id"], None) for strand in read(folder, "server-review/assessment-rubric.json")["strands"]]
            for strand, subskill in targets:
                eligible = [r for r in rows if r["id"] not in exposed and keys[r["id"]]["primaryStrand"] == strand
                            and (subskill is None or keys[r["id"]]["subskillId"] == subskill)]
                if not eligible:
                    fail("DISCOVERY_INSUFFICIENT", "No unseen scenario for the exact subskill.")
                row = rng.choice(eligible)
                overlay = overrides[row["id"]]
                step = question({**row, **overlay}, keys[row["id"]], "synthesis", rng)
                step.update(explorer=True, illustration=overlay.get("visual"))
                steps.append(step)
        else:
            teaching = read(folder, "content/teaching-scenes.json")
            scenes = teaching["scenes"]
            if number == 3:
                scenes = balanced(scenes, ("privacy", "agency", "ethics"), tags, 3, rng, seen)
            for row in scenes:
                lines = [row["openingAr"], *(entry["textAr"] for entry in row["dialogue"])] if number == 2 else [row["setupAr"], row["closingAr"]]
                if variant := row.get("optionalInterestVariant"):
                    lines.append(variant["defaultAr"])
                steps.append(dict(id=row["id"], phase="learn", title=row["titleAr"],
                                  text=lines,
                                  branches=row.get("branches"), visual=row.get("visualDirectionAr", row.get("stagingAr"))))
            if number == 3:
                steps.append({"phase": "learn", "text": [teaching["supportClosingAr"]]})
            steps.append({"phase": "self-check", "text": [], "options": [
                {"id": row["id"], "label": row["textAr"]} for row in lesson["selfCheckOptions"]]})
            for bank, key_file, phase in (("formative-assessment", "formative-keys", "formative"),
                                          ("practice-bank", "practice-keys", "practice"),
                                          ("mastery-assessment", "mastery-keys", "mastery")):
                rows, keys = import_bank(folder, bank, key_file)
                if phase == "formative":
                    rows = rows[:2]
                if phase == "practice":
                    rows = da02_plan(rows, keys, tags, rng, seen) if number == 2 else balanced(
                        rows, ("privacy", "agency", "ethics", "help"), tags, 4, rng, seen)
                    rng.shuffle(rows)
                steps.extend(question(row, keys[row["id"]], phase, rng) for row in rows)
            fallbacks = {row["conceptId"]: row["textAr"] for row in read(folder, "tutor/fallback-messages.json")["messages"]}
    return dict(title=title, version=version, steps=steps, index=0, revision=1, events={}, answers={}, fallbacks=fallbacks)


class PreviewCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    command: Literal["start", "resume", "reset", "next", "answer", "reassess", "scene"]
    event: UUID | None = None
    revision: int | None = Field(default=None, ge=1)
    value: str | None = Field(default=None, max_length=64)
    interests: list[Literal["art_design", "science", "nature", "space", "robotics", "stories", "sports", "puzzles"]] = Field(
        default_factory=list, max_length=8)


class PreviewStore:
    def __init__(self, path=None):
        self.path = path
        self.sessions = {}
        self.exposed = {}
        self.lock = Lock()
        if path is not None and path.is_file():
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.sessions = {tuple(key): state for key, state in saved["sessions"]}
            self.exposed = {tuple(key): set(items) for key, items in saved["exposed"]}

    def save(self):
        if self.path is None:
            return
        scratch = self.path.with_suffix(".tmp")
        scratch.write_text(json.dumps({
            "sessions": list(self.sessions.items()),
            "exposed": [(key, sorted(items)) for key, items in self.exposed.items()],
        }, ensure_ascii=False), encoding="utf-8")
        scratch.replace(self.path)

    def reset_owner(self, owner):
        with self.lock:
            for key in [key for key in self.sessions if key[:3] == owner]:
                del self.sessions[key]
            self.exposed.pop(owner, None)
            self.save()


def view(state):
    index = state["index"]
    steps = state["steps"]
    result = dict(version=state["version"], title=state["title"], index=index, total=len(steps),
                  revision=state["revision"], complete=index == len(steps), mastery=None,
                  preview=True, progression=False, evidenceKind="development-only")
    if index == len(steps):
        synthesis = [state["answers"].get(str(i), {}) for i, row in enumerate(steps) if row["phase"] == "synthesis"]
        if state["version"] == DA04_VISUAL:
            result["explorerComplete"] = explorer_overlay()[0]["endAr"]
        elif synthesis:
            result["previewEvidence"] = {
                "actions": sum(answer.get("action", False) for answer in synthesis),
                "reasons": sum(answer.get("reason", False) for answer in synthesis),
                "items": len(synthesis),
            }
        result["canReassess"] = any(
            row["phase"] == "synthesis" and not all(state["answers"].get(str(i), {}).get(part, False) for part in ("action", "reason"))
            for i, row in enumerate(steps))
        return result
    row = steps[index]
    reason = row["phase"] == "synthesis" and "action" in state["answers"].get(str(index), {})
    result["step"] = {key: row[key] for key in ("phase", "title", "sceneId", "text", "visual", "branches", "options") if key in row}
    if row["phase"] == "visual-discover":
        result["step"]["pairs"] = row["pairs"]
    if row["phase"] == "visual-practice":
        result["step"]["cards"] = [
            {key: card[key] for key in ("id", "image", "text")} for card in row["cards"]
        ]
        attempts = state["answers"].get(str(index), {}).get("practiceAttempts", [])
        if attempts:
            result["step"]["practiceResult"] = attempts[-1]["result"]
    if row["phase"] == "visual-assessment":
        result["step"].update(image=row["image"], number=index - 2)
    if row["phase"].startswith("human-"):
        result["step"].update({key: row[key] for key in ("image", "number", "comparisons") if key in row})
        previous = state["answers"].get(str(index), {})
        if row["phase"] == "human-interests" and (choice := previous.get("interest")):
            result["step"].update(interest=choice, example=row["examples"][choice], interestSource=row["interestSource"])
        if row["phase"] == "human-practice":
            result["step"]["cards"] = [{key: card[key] for key in ("id", "image", "text", "options")} for card in row["cards"]]
            if attempts := previous.get("practiceAttempts"):
                result["step"]["practiceResult"] = attempts[-1]["result"]
    if row["phase"].startswith("safety-"):
        result["step"].update({key: row[key] for key in ("buttonLabel", "pairs", "number", "image", "instruction") if key in row})
        if row["phase"] == "safety-practice":
            result["step"]["cards"] = [
                {key: card[key] for key in ("id", "title", "image", "text", "options")} for card in row["cards"]
            ]
            if attempts := state["answers"].get(str(index), {}).get("practiceAttempts"):
                result["step"].update(practiceResult=attempts[-1]["result"], closing=row["closing"])
    if reason:
        result["step"].update(text=row["reasonPrompt"], options=row["reasonOptions"], reason=True)
    if row.get("explorerButton"):
        result["step"]["explorerButton"] = row["explorerButton"]
    if row.get("explorer"):
        copy = explorer_overlay()[0]
        current = index + (steps[0]["phase"] == "synthesis")
        count = sum(step["phase"] == "synthesis" for step in steps)
        result["step"].update(
            explorer=True, situation=row["text"],
            position=copy["progressLabelAr"].replace("{current}", str(current)) if count == 6 else f"الموقف {current} من {count}",
            confirm=(copy["finalReasonConfirmAr"] if index + 1 == len(steps) else copy["reasonConfirmAr"])
            if reason else copy["actionConfirmAr"],
            acknowledgment=copy["neutralAcknowledgmentAr"] if reason else None,
        )
        if image := row["illustration"]:
            result["step"]["illustration"] = {
                "src": explorer_image(image["path"]), "alt": image["altAr"],
                "pairedDevices": image["path"] == "images/01_sound_devices.png",
            }
    result["teachingCount"] = sum(step["phase"] == "learn" for step in steps)
    result["feedback"] = state.get("feedback")
    return result


def mutate(state, command):
    index = state["index"]
    steps = state["steps"]
    if command.command == "scene":
        require_index = command.value is not None and command.value.isascii() and command.value.isdecimal()
        if not require_index or int(command.value) >= len(steps) or steps[int(command.value)]["phase"] != "learn":
            fail("DISCOVERY_SCENE", "Only teaching scenes are seekable.", 422)
        state["index"] = int(command.value)
        state["feedback"] = None
        return
    if index >= len(steps):
        fail("DISCOVERY_CLOSED", "Stage is closed.")
    row = steps[index]
    if command.command == "next":
        if row["phase"] in {"visual-practice", "human-practice", "safety-practice"}:
            if not state["answers"].get(str(index), {}).get("practiceAttempts"):
                fail("DISCOVERY_ANSWER_REQUIRED", "Submit the practice selection first.")
        elif row["phase"] not in {"learn", "visual-intro", "visual-discover", "human-comparisons", "human-interests",
                                 "safety-intro", "safety-discover"}:
            fail("DISCOVERY_ANSWER_REQUIRED", "Submit the assigned answer first.")
    elif command.command == "answer":
        if row["phase"] == "human-interests":
            if command.value not in row["examples"]:
                fail("DISCOVERY_ANSWER_INVALID", "Unknown interest choice.", 422)
            state["answers"].setdefault(str(index), {})["interest"] = command.value
            return
        if row["phase"] in {"human-practice", "safety-practice"}:
            choices = (command.value or "").split(",")
            if len(choices) != len(row["cards"]) or any(
                choice not in {option["id"] for option in card["options"]}
                for card, choice in zip(row["cards"], choices)
            ):
                fail("DISCOVERY_ANSWER_INVALID", "Unknown practice choice.", 422)
            graded = {card["id"]: card["correct"] == choice for card, choice in zip(row["cards"], choices)}
            result = {"selected": choices, "matched": all(graded.values()),
                      "messages": [card["feedback"] for card in row["cards"] if not graded[card["id"]]]}
            if row["phase"] == "safety-practice":
                result["explanations"] = [card["feedback"] for card in row["cards"]]
            state["answers"].setdefault(str(index), {}).setdefault("practiceAttempts", []).append({
                "evidence": graded, "result": result,
            })
            return
        if row["phase"] == "visual-practice":
            selected = command.value.split(",") if command.value else []
            if (command.value is None or len(set(selected)) != len(selected)
                    or not set(selected) <= {card["id"] for card in row["cards"]}):
                fail("DISCOVERY_ANSWER_INVALID", "Unknown practice selection.", 422)
            evidence = {card["sourceId"]: (card["id"] in selected) == card["expected"] for card in row["cards"]}
            result = {"selected": selected, "matched": all(evidence.values()), "messages": [
                f"{card['text']} {card['feedback']}" for card in row["cards"] if not evidence[card["sourceId"]]
            ]}
            state["answers"].setdefault(str(index), {}).setdefault("practiceAttempts", []).append(
                {"evidence": evidence, "result": result}
            )
            return
        if not row.get("options"):
            fail("DISCOVERY_ANSWER_INVALID", "No answer is assigned.", 422)
        response = state["answers"].setdefault(str(index), {})
        reason = row["phase"] == "synthesis" and "action" in response
        options = row["reasonOptions"] if reason else row["options"]
        if command.value not in {opt["id"] for opt in options}:
            fail("DISCOVERY_ANSWER_INVALID", "Unknown assigned option.", 422)
        correct = command.value == row.get("reasonCorrect" if reason else "correct")
        response["reason" if reason else "action"] = correct
        if row["phase"] == "safety-assessment":
            response.update(itemId=row["id"], conceptId=row["concept"], optionId=command.value)
        if row["phase"] == "synthesis" and not reason:
            return
        state["feedback"] = None
        if row["phase"] == "formative" and not correct:
            state["feedback"] = next((state["fallbacks"][c] for c in row["concepts"] if c in state["fallbacks"]), None)
        if row["phase"] == "practice" and index + 1 < len(steps) and steps[index + 1]["phase"] == "practice":
            state["feedback"] = ("أحسنت!" if correct else row.get("practiceFeedback"))
    else:
        fail("DISCOVERY_COMMAND", "Unsupported command.", 422)
    state["index"] += 1


@router.get("/status")
def status(request: Request, school_slug: SchoolSlug, token: SessionToken, db: Database):
    authorized(request, db, school_slug, token)
    return {"enabled": True}


def authorized(request, db, school_slug, token):
    if request.url.hostname not in {"127.0.0.1", "localhost", "::1"} or not request.client or request.client.host not in {
        "127.0.0.1", "::1",
    }:
        fail("DISCOVERY_DISABLED", "Local preview only.", 404)
    return principal(db, school_slug, token)


@router.post("/{stage}")
def run(stage: str, command: PreviewCommand, request: Request, school_slug: SchoolSlug, token: SessionToken, db: Database):
    student = authorized(request, db, school_slug, token)
    member = student.membership
    if stage not in STAGES:
        fail("DISCOVERY_UNKNOWN", "Unknown preview stage.", 404)
    store = request.app.state.discovery_preview
    owner = tuple(map(str, (member.school_id, member.classroom_id, member.id)))
    overlay = {STAGES[0]: DA01_VISUAL, STAGES[1]: DA02_VISUAL, STAGES[2]: DA03_VISUAL, STAGES[3]: DA04_VISUAL}[stage]
    key = (*owner, stage, overlay) if overlay else (*owner, stage)
    with store.lock:
        state = store.sessions.get(key)
        if stage == STAGES[-1] and command.command != "reset" and state is None:
            legacy_key = (*owner, stage)
            legacy = store.sessions.get(legacy_key)
            if legacy and 0 < legacy["index"] < len(legacy["steps"]):
                key, state = legacy_key, legacy
        if state is None and command.command == "resume":
            fail("DISCOVERY_MISSING", "No saved preview.", 404)
        if command.command in {"start", "reset"}:
            if state is None or command.command == "reset":
                exposed = store.exposed.setdefault(owner, set())
                seen = {row["id"] for row in state["steps"]
                        if row["phase"] in {"learn", "practice"} and "id" in row} if state else set()
                seed = uuid4().hex
                if stage == STAGES[0]:
                    state = compile_visual_da01(seed)
                elif stage == STAGES[1]:
                    interests = command.interests or get_profile(db, student).interests
                    state = compile_visual_da02(seed, interests, "preview" if command.interests else "profile")
                elif stage == STAGES[2]:
                    state = compile_visual_da03(seed)
                else:
                    state = compile_plan(stage, command.interests, seed, exposed, seen=seen)
                store.sessions[key] = state
                exposed.update(row["id"] for row in state["steps"] if row["phase"] == "synthesis")
                store.save()
            return view(state)
        if state is None:
            fail("DISCOVERY_MISSING", "No saved preview.", 404)
        if command.command == "resume":
            return view(state)
        event = str(command.event)
        signature = [command.command, command.value, command.revision]
        previous = state["events"].get(event)
        if previous:
            if signature != previous[0]:
                fail("DISCOVERY_REPLAY", "Conflicting replay.")
            return previous[1]
        if command.event is None or command.revision != state["revision"]:
            fail("PROGRESS_CHANGED", "Preview revision changed.")
        if command.command == "reassess":
            if stage != STAGES[-1] or not view(state).get("canReassess"):
                fail("DISCOVERY_CLOSED", "No reassessment is due.")
            targets = [(row["strand"], row["subskill"]) for i, row in enumerate(state["steps"])
                       if row["phase"] == "synthesis" and not all(state["answers"][str(i)].values())]
            next_state = compile_plan(stage, [], event, store.exposed[owner], targets)
            store.exposed[owner].update(row["id"] for row in next_state["steps"])
            next_state.update(events=state["events"], revision=state["revision"])
        else:
            next_state = deepcopy(state)
            mutate(next_state, command)
        next_state["revision"] += 1
        payload = view(next_state)
        next_state["events"][event] = (signature, payload)
        store.sessions[key] = next_state
        store.save()
        return payload
