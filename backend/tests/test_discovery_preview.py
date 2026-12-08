import asyncio
import json
from collections import Counter
from itertools import combinations
from uuid import uuid4

import pytest
from sqlalchemy.engine import URL

from app.api.discovery_preview import (
    INTERESTS, ROOT, STAGES, PreviewCommand, PreviewStore, compile_plan, compile_visual_da01, compile_visual_da02,
    compile_visual_da03, explorer_overlay,
    da02_plan, import_bank, mutate, view,
)
from app.config import Settings
from app.main import create_app
from app.services.access_errors import AccessError
from test_access_api import authorization, client_for, database, path, sign_in


def test_da02_mix_and_interest_union():
    rows, keys = import_bank(ROOT / "da-02", "practice-bank", "practice-keys")
    import random

    tags = sorted(INTERESTS.values())
    for count in range(len(tags) + 1):
        for selected in combinations(tags, count):
            chosen = da02_plan(rows, keys, set(selected), random.Random(42))
            assert Counter(row["difficulty"] for row in chosen) == {
                "introductory": 5, "intermediate": 2, "advanced": 1,
            }
            assert len({row["id"] for row in chosen}) == 8
            assert sum(bool(set(row["interestTags"]) & set(selected)) for row in chosen) <= 4
            assert {c for row in chosen for c in row["conceptIds"]} == {
                "capability", "emotion", "learn", "error", "agency", "context",
            }


@pytest.mark.parametrize("stage", STAGES)
def test_pinned_plan_and_public_payload(stage, tmp_path):
    state = compile_plan(stage, list(INTERESTS), 8)
    assert state == compile_plan(stage, list(INTERESTS), 8)
    path = tmp_path / "preview.json"
    store = PreviewStore(path)
    store.sessions[("synthetic", stage)] = state
    store.save()
    assert PreviewStore(path).sessions[("synthetic", stage)] == state
    assert view(state)["mastery"] is None
    for index, row in enumerate(state["steps"]):
        state["index"] = index
        payload = view(state)["step"]
        assert not {"correct", "reasonCorrect", "reasonOptions", "hint", "feedback", "subskill"} & payload.keys()
        if "correct" in row:
            assert len(payload["options"]) == len(row["options"])


def test_action_lock_and_targeted_exact_subskill():
    state = compile_plan(STAGES[-1], [], 42)
    assert len(state["steps"]) == 7
    mutate(state, PreviewCommand(command="next"))
    item = state["steps"][1]
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="answer", value=item["reasonCorrect"]))
    mutate(state, PreviewCommand(command="answer", value=item["correct"]))
    assert view(state)["step"]["reason"]
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="answer", value=item["correct"]))
    mutate(state, PreviewCommand(command="answer", value=item["reasonCorrect"]))
    assert state["answers"]["1"] == {"action": True, "reason": True}
    earlier = {row["id"] for row in state["steps"] if row["phase"] == "synthesis"}
    next_plan = compile_plan(STAGES[-1], [], 17, earlier, [(item["strand"], item["subskill"])])
    selected = next_plan["steps"][0]
    assert selected["id"] not in earlier
    assert selected["subskill"] == item["subskill"]


def test_explorer_overlay_preserves_all_keys_and_only_delivers_assigned_stage():
    bank, keys = import_bank(ROOT / "da-04", "assessment-bank", "assessment-keys")
    copy, overlays = explorer_overlay()
    assert len(bank) == len(overlays) == copy["bankCount"] == 36
    assert {row["id"] for row in bank} == overlays.keys() == keys.keys()
    images = set()
    for row in bank:
        overlay = overlays[row["id"]]
        for field, correct in (("options", "correctOptionId"), ("reasonOptions", "correctReasonOptionId")):
            ids = [opt["id"] for opt in overlay[field]]
            assert len(ids) == 3 and set(ids) == {opt["id"] for opt in row[field]}
            assert keys[row["id"]][correct] in ids
        if "visual" in overlay:
            images.add(keys[row["id"]]["primaryStrand"])
    assert len(images) == 6
    scanned = set()
    for seed in range(30):
        state = compile_plan(STAGES[-1], [], seed)
        assert state["version"] == copy["version"]
        assert len({row["strand"] for row in state["steps"][1:]}) == 6
        for index, row in enumerate(state["steps"][1:], 1):
            state["index"] = index
            step = view(state)["step"]
            assert "reasonOptions" not in step and "correct" not in step
            assert step["situation"] == overlays[row["id"]]["promptAr"]
            if "visual" in overlays[row["id"]]:
                assert step["illustration"]["src"].startswith("data:image/png;base64,")
                scanned.add(row["id"])
            else:
                assert "illustration" not in step
            mutate(state, PreviewCommand(command="answer", value=row["correct"]))
            reason = view(state)["step"]
            assert reason["situation"] == step["situation"] and reason["reason"]
            assert reason["illustration"] == step["illustration"] if "illustration" in step else "illustration" not in reason
            mutate(state, PreviewCommand(command="answer", value=row["reasonCorrect"]))
        assert view(state)["explorerComplete"] == copy["endAr"]
        assert view(state)["mastery"] is None and "previewEvidence" not in view(state)
    assert scanned == set(copy["previewVisualSampleItemIds"])
    with pytest.raises(AccessError, match="DISCOVERY_INSUFFICIENT"):
        compile_plan(STAGES[-1], [], 42, set(keys))


def test_short_visual_da01_practice_and_assessment_are_separate():
    state = compile_visual_da01(17)
    assert state == compile_visual_da01(17)
    assert [row["phase"] for row in state["steps"]] == [
        "visual-intro", "visual-discover", "visual-practice", *["visual-assessment"] * 4,
    ]
    assert len(state["steps"][1]["pairs"]) == 3
    assert sum(bool(row.get("image")) for row in state["steps"][3:]) == 2
    for _ in range(2):
        mutate(state, PreviewCommand(command="next"))
    cards = state["steps"][2]["cards"]
    assert len(cards) == 6 and sum(card["expected"] for card in cards) == 3
    assert all(set(card) == {"id", "image", "text"} for card in view(state)["step"]["cards"])
    assert "practiceResult" not in view(state)["step"]
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="answer", value="unknown"))
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="next"))
    mutate(state, PreviewCommand(command="answer", value=""))
    assert not view(state)["step"]["practiceResult"]["matched"]
    selected = ",".join(card["id"] for card in cards if card["expected"])
    mutate(state, PreviewCommand(command="answer", value=selected))
    assert view(state)["step"]["practiceResult"]["matched"]
    assert len(state["answers"]["2"]["practiceAttempts"]) == 2
    mutate(state, PreviewCommand(command="next"))
    for number in range(1, 5):
        public = view(state)
        assert public["step"]["number"] == number
        assert not {"correct", "practiceResult", "cards", "hint"} & public["step"].keys()
        assert public["feedback"] is None
        mutate(state, PreviewCommand(command="answer", value=public["step"]["options"][0]["id"]))
    assert view(state)["complete"] and view(state)["mastery"] is None


def test_short_visual_da02_interest_scope_and_protected_assessment():
    saved_profile_interests = ["space"]
    interest_examples = json.loads(
        (ROOT / "da-02" / "short-visual" / "lesson.json").read_text(encoding="utf-8")
    )["interests"]
    state = compile_visual_da02(17, saved_profile_interests)
    assert len(view(state)["step"]["comparisons"]) == 3
    mutate(state, PreviewCommand(command="next"))
    options = view(state)["step"]["options"]
    assert {option["id"] for option in options} == {
        "art_design", "science", "nature", "space", "robotics", "stories", "sports", "puzzles"
    }
    assert "interestSource" not in view(state)["step"]
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="answer", value="not-an-interest"))
    mutate(state, PreviewCommand(command="answer", value="space"))
    assert view(state)["step"]["interestSource"] == "profile"
    assert view(state)["step"]["example"] == interest_examples["space"][1]
    mutate(state, PreviewCommand(command="answer", value="sports"))
    assert any(
        option["id"] == "sports" and option["label"] == interest_examples["sports"][0]
        for option in view(state)["step"]["options"]
    )
    assert view(state)["step"]["example"] == interest_examples["sports"][1]
    assert saved_profile_interests == ["space"]
    mutate(state, PreviewCommand(command="next"))
    public_cards = view(state)["step"]["cards"]
    assert len(public_cards) == 3 and all(len(card["options"]) == 3 for card in public_cards)
    assert all("correct" not in card and "feedback" not in card for card in public_cards)
    choices = ",".join(card["correct"] for card in state["steps"][2]["cards"])
    assert len(choices) <= 64
    mutate(state, PreviewCommand(command="answer", value=choices))
    assert view(state)["step"]["practiceResult"]["matched"]
    mutate(state, PreviewCommand(command="next"))
    for number in range(1, 5):
        result = view(state)
        assert result["step"]["number"] == number and bool(result["step"]["image"]) == (number <= 2)
        assert result["feedback"] is None and "correct" not in result["step"]
        mutate(state, PreviewCommand(command="answer", value=result["step"]["options"][0]["id"]))
    assert view(state)["complete"] and view(state)["mastery"] is None
    default = compile_visual_da02(17, [])
    default["index"] = 1
    assert len(view(default)["step"]["options"]) == 8
    mutate(default, PreviewCommand(command="answer", value="space"))
    assert view(default)["step"]["interestSource"] == "activity"

def test_routes_absent_by_default_and_remote_database_rejected():
    app = create_app(Settings(_env_file=None))
    assert not any("discovery-preview" in path for path in app.openapi()["paths"])
    remote = URL.create("postgresql", host="example.test", database="synthetic")
    with pytest.raises(RuntimeError, match="loopback"):
        create_app(Settings(_env_file=None, database_url=remote.render_as_string(), discovery_preview=True))


def test_short_visual_da03_feedback_is_practice_only_and_evidence_is_scoped():
    state = compile_visual_da03(17)
    assert state == compile_visual_da03(17)
    mutate(state, PreviewCommand(command="next"))
    assert len(view(state)["step"]["pairs"]) == 3
    assert all(len(pair["cards"]) == 2 for pair in view(state)["step"]["pairs"])
    mutate(state, PreviewCommand(command="next"))
    public = view(state)["step"]
    assert len(public["cards"]) == 3
    assert "closing" not in public and "practiceResult" not in public
    assert all("correct" not in card and "feedback" not in card for card in public["cards"])
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="next"))
    with pytest.raises(AccessError):
        mutate(state, PreviewCommand(command="answer", value="authors-option-id"))
    cards = state["steps"][2]["cards"]
    wrong = ",".join(next(o["id"] for o in card["options"] if o["id"] != card["correct"]) for card in cards)
    mutate(state, PreviewCommand(command="answer", value=wrong))
    assert len(view(state)["step"]["practiceResult"]["messages"]) == 3
    right = ",".join(card["correct"] for card in cards)
    mutate(state, PreviewCommand(command="answer", value=right))
    assert view(state)["step"]["practiceResult"]["matched"]
    assert "شخص كبير" in view(state)["step"]["closing"]
    mutate(state, PreviewCommand(command="next"))
    for index, concept in enumerate(("privacy", "agency", "ethics", "help"), 3):
        result = view(state)
        assert result["feedback"] is None
        assert set(result["step"]) == {"phase", "text", "title", "options", "number", "image", "instruction", "visual"}
        assert result["step"]["visual"] is None
        assert bool(result["step"]["image"]) == (index < 5)
        option = result["step"]["options"][0]["id"]
        mutate(state, PreviewCommand(command="answer", value=option))
        assert state["answers"][str(index)]["conceptId"] == concept
    assert view(state)["complete"] and view(state)["mastery"] is None


def test_preview_membership_and_idempotency(database, tmp_path):  # noqa: F811
    settings, _, alpha, beta, _ = database
    settings = settings.model_copy(update={
        "discovery_preview": True, "discovery_preview_state": tmp_path / "preview.json",
    })

    async def scenario():
        async with client_for(settings, base_url="http://127.0.0.1") as client:
            student = authorization((await sign_in(client, alpha, "student"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            route = path(alpha, "learning/discovery-preview/v1/explorer-challenge")
            started = await client.post(route, headers=student, json={"command": "start"})
            assert started.status_code == 200, started.text
            assert (await client.post(route, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(route, headers=other, json={"command": "resume"})).status_code in {401, 403}
            assert (await client.post(path(beta, "learning/discovery-preview/v1/explorer-challenge"),
                                      headers=other, json={"command": "resume"})).status_code == 404
            step = await client.post(route, headers=student, json={
                "event": str(uuid4()), "revision": started.json()["revision"], "command": "next",
            })
            action = step.json()
            assert "reason" not in action["step"] and "reasonOptions" not in action["step"]
            event = {"event": str(uuid4()), "revision": action["revision"], "command": "answer",
                     "value": action["step"]["options"][0]["id"]}
            saved = await client.post(route, headers=student, json=event)
            replay = await client.post(route, headers=student, json=event)
            assert saved.status_code == replay.status_code == 200
            assert saved.json() == replay.json()
            assert saved.json()["step"]["reason"]
            assert (await client.post(route, headers=student, json={
                **event, "value": action["step"]["options"][1]["id"],
            })).status_code == 409
            assert (await client.post(route, headers=student, json={"command": "resume"})).json() == saved.json()
            assert (await client.post(route, headers=student, json={"command": "reset"})).json()["index"] == 0
    asyncio.run(scenario())
