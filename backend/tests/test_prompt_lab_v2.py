import asyncio
from datetime import UTC, datetime, timedelta
from itertools import product
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session
from pydantic import ValidationError

from app.api.prompt_lab_v2 import ACTIVITY_PREFIX, VERSION, StationCommand, content, resolve_build_reply, roadmap
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import EnrollmentCode, School
from app.services.access import enrollment_digest
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401


def test_prompt_lab_draft_manifest_and_review_exports_are_versioned():
    data = content()
    assert data["journey"]["content_version"] == VERSION == "t12-v2-proposal.1"
    assert data["journey"]["review_status"] == "draft"
    assert {key: len(items) for key, items in data["byStage"].items()} == {
        "different-prompts": 3, "add-context": 4, "create-prompt": 3,
        "prompt-coach": 3, "refine-compare": 1,
    }
    assert len(data["knowledge"]["chunks"]) == 20
    assert len(data["misconceptions"]["misconceptions"]) == 14
    assert len(data["mappings"]["mappings"]) == 14
    assert all(entry["student_index"] is False for entry in data["mappings"]["mappings"])


def test_twelve_build_reply_resolver_covers_all_48_combinations_without_key_output():
    data = content()
    checked = 0
    for item in data["byStage"]["create-prompt"]:
        key = data["keys"][item["id"]]
        groups = [part["options"] for part in item["parts"]]
        for options in product(*groups):
            choices = {part["id"]: option["id"] for part, option in zip(item["parts"], options, strict=True)}
            reply, correct = resolve_build_reply(item, key, choices)
            assert reply and all(choice not in reply for choice in choices.values())
            assert correct is (choices == key["correct_part_ids"])
            checked += 1
    assert checked == 48
    assert resolve_build_reply(data["byStage"]["create-prompt"][0], data["keys"]["PL03-party"], {
        "action": "action1", "count": "count1", "audience": "audience0", "format": "format0",
    })[0] == "كان يا ما كان، في مدرسة جميلة اجتمع الأصدقاء للاحتفال."


def test_prompt_lab_roadmap_honors_existing_prerequisite_and_approval_metadata():
    stations = content()["journey"]["stations"]
    first, final = stations[0]["id"], stations[-1]["id"]
    world = {"id": "prompt_lab", "lessons": [{"id": final, "requires": [first]}]}
    result = roadmap(world, {})
    locked = next(node for node in result["lessons"] if node["id"] == final)
    assert locked["state"] == "locked" and not locked["playable"]
    assert locked["reason"] == "PREREQUISITES_REQUIRED"

    world["lessons"][0] = {"id": final, "approval": True}
    result = roadmap(world, {})
    locked = next(node for node in result["lessons"] if node["id"] == final)
    assert locked["state"] == "locked" and not locked["playable"]
    assert locked["reason"] == "TEACHER_APPROVAL_REQUIRED"


def test_prompt_bridge_schema_rejects_raw_text_and_keeps_final_ungraded():
    with pytest.raises(ValidationError):
        StationCommand(command="practice-step", item="PL04-bedtime-write", event=uuid4(), revision=1, text="raw child prompt")
    compare_item = content()["byStage"]["different-prompts"][0]["id"]
    context_item = content()["byStage"]["add-context"][0]["id"]
    assert StationCommand(command="reveal", item=compare_item, value="a", event=uuid4(), revision=1).value == "a"
    assert StationCommand(command="reveal", item=context_item, event=uuid4(), revision=1).value is None
    final = StationCommand(command="justification", item="PL05-rain-revise", event=uuid4(), revision=1, criteria=["topic", "length"])
    assert final.criteria == ["topic", "length"]
    assert final.model_dump()["value"] is None


def test_prompt_lab_student_flow_privacy_resume_and_classroom_isolation(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"prompt_lab_v2_student_flow": True})
    other_room_code = "T12-SECOND-ROOM-SYNTHETIC"
    with Session(engine) as db, db.begin():
        school_id = db.scalar(select(School.id).where(School.slug == alpha.slug))
        db.add(EnrollmentCode(
            school_id=school_id, classroom_id=alpha.classroom_ids[1],
            code_digest=enrollment_digest(settings.access_key(), school_id, other_room_code),
            created_at=datetime.now(UTC), expires_at=datetime.now(UTC) + timedelta(hours=1),
        ))

    async def scenario():
        async with client_for(settings) as client:
            learner = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            outside = authorization((await sign_in(client, beta, "student"))["session_token"])
            base = path(alpha, "learning/prompt-lab/v2/stations")
            worlds = await client.get(path(alpha, "learning/worlds"), headers=learner)
            prompt_world = next(world for world in worlds.json()["worlds"] if world["id"] == "prompt_lab")
            assert [node["id"] for node in prompt_world["lessons"]] == list(content()["station"])
            assert all(node["presentation"] == "prompt-lab-v2" for node in prompt_world["lessons"])
            denied = await client.post(f"{base}/different-prompts", headers=teacher, json={"command": "start"})
            assert denied.status_code == 403
            denied = await client.post(f"{base}/different-prompts", headers=outside, json={"command": "start"})
            assert denied.status_code in {401, 403, 404}

            second = await client.post(path(alpha, "auth/student/register"), json={
                "username": "t12-second-room", "password": "synthetic safe passphrase", "classroom_code": other_room_code,
            })
            assert second.status_code == 201, second.text
            other_room = authorization(second.json()["session_token"])
            missing = await client.post(f"{base}/different-prompts", headers=other_room, json={"command": "resume"})
            problem(missing, 404, "PROGRESS_NOT_FOUND")

            async def act(stage, state, command, *, item=None, value=None, selections=None, criteria=None, event=None, repeat=False):
                event = event or uuid4()
                body = {"command": command, "event": str(event), "revision": state["revision"], "item": item or state["current"]["id"]}
                if value is not None: body["value"] = value
                if selections is not None: body["selections"] = selections
                if criteria is not None: body["criteria"] = criteria
                response = await client.post(f"{base}/{stage}", headers=learner, json=body)
                assert response.status_code == 200, response.text
                if repeat:
                    replay = await client.post(f"{base}/{stage}", headers=learner, json=body)
                    assert replay.status_code == 200 and replay.json() == response.json()
                return response.json(), event

            # Two separately revealed authored replies precede server grading.
            state = (await client.post(f"{base}/different-prompts", headers=learner, json={"command": "start"})).json()
            assert "correct_option_id" not in str(state) and "retry_hint_ar" not in str(state)
            item = state["current"]["id"]
            state, first_event = await act("different-prompts", state, "reveal", value="a", repeat=True)
            assert state["shownReply"]["optionId"] == "a"
            early = await client.post(f"{base}/different-prompts", headers=learner, json={
                "command": "answer", "value": "b", "item": item, "event": str(uuid4()), "revision": state["revision"],
            })
            problem(early, 409, "INVALID_TRANSITION")
            state, _ = await act("different-prompts", state, "reveal", value="b")
            right = content()["keys"][item]["correct_option_id"]
            wrong = "b" if right == "a" else "a"
            state, _ = await act("different-prompts", state, "answer", value=wrong)
            assert state["feedback"]["kind"] == "retry" and state["current"]["answered"]
            state, _ = await act("different-prompts", state, "next")
            assert state["index"] == 1

            # Wrong context selection receives no answer; correct selection still requires resend.
            state = (await client.post(f"{base}/add-context", headers=learner, json={"command": "start"})).json()
            item = state["current"]["id"]
            state, _ = await act("add-context", state, "reveal")
            key = content()["keys"][item]
            wrong = next(option["id"] for option in state["current"]["options"] if option["id"] != key["correct_option_id"])
            state, _ = await act("add-context", state, "answer", value=wrong)
            assert state["feedback"]["kind"] == "retry" and state["current"]["improvedPrompt"] is None
            state, _ = await act("add-context", state, "answer", value=key["correct_option_id"])
            assert state["current"]["improvedPrompt"] and state["current"]["afterReply"] is None
            state, _ = await act("add-context", state, "resend")
            assert state["current"]["afterReply"] == key["after_reply_ar"]
            state, _ = await act("add-context", state, "next")
            assert state["index"] == 1

            # Server resolves each submitted build; the choice IDs, not raw prompts, are evidence.
            state = (await client.post(f"{base}/create-prompt", headers=learner, json={"command": "start"})).json()
            item = state["current"]["id"]
            key = content()["keys"][item]
            correct_choices = key["correct_part_ids"]
            wrong_choices = dict(correct_choices); wrong_choices["count"] = "count0" if correct_choices["count"] != "count0" else "count1"
            state, _ = await act("create-prompt", state, "send", selections=wrong_choices)
            assert state["current"]["lastCorrect"] is False and state["current"]["reply"]
            state, _ = await act("create-prompt", state, "send", selections=correct_choices)
            assert state["current"]["solved"] is True
            attempt_result = await client.get(f"{base}/create-prompt/result", headers=learner)
            assert attempt_result.status_code == 200 and attempt_result.json()["mastery"] is None
            assert all("text" not in str(record["response"]).lower() for record in attempt_result.json()["attempts"])

            # Free text is rejected by the schema and stays in the browser; server gets IDs only.
            state = (await client.post(f"{base}/prompt-coach", headers=learner, json={"command": "start"})).json()
            invalid = await client.post(f"{base}/prompt-coach", headers=learner, json={
                "command": "practice-step", "item": state["current"]["id"], "event": str(uuid4()),
                "revision": state["revision"], "text": "اكتب قصة شخصية synthetic-only",
            })
            problem(invalid, 422, "VALIDATION_ERROR")
            state, _ = await act("prompt-coach", state, "practice-step")
            assert state["rawTextPersisted"] is False and state["mastery"] is None
            state, _ = await act("prompt-coach", state, "hint")
            assert state["hint"] and "hintCount" in state
            hints = await client.get(f"{base}/prompt-coach/result", headers=learner)
            assert hints.json()["hints"] and hints.json()["rawTextPersisted"] is False

            # Independent writing records no raw draft and never claims correctness/mastery.
            state = (await client.post(f"{base}/refine-compare", headers=learner, json={"command": "start"})).json()
            state, _ = await act("refine-compare", state, "lock-independent")
            assert state["current"]["textSubmitted"] and state["current"]["afterReply"]
            state, _ = await act("refine-compare", state, "justification", criteria=["topic", "audience"])
            assert state["current"]["justificationSaved"]
            ungraded = await client.get(f"{base}/refine-compare/result", headers=learner)
            assert ungraded.status_code == 200
            assert all(row["correct"] is None for row in ungraded.json()["attempts"])
            state, _ = await act("refine-compare", state, "complete")
            assert state["complete"] is True and state["mastery"] is None
            assert state["rawTextPersisted"] is False and len(state["closingBubbles"]) == 2

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            rows = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity.like(f"{ACTIVITY_PREFIX}%"))))
            assert rows
            assert all(row.response.get("curriculumVersion") == VERSION for row in rows)
            assert all(row.response.get("rawTextPersisted") is False for row in rows)
            assert all("synthetic-only" not in str(row.response) for row in rows)
            assert any(row.correct is None for row in rows)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.release == VERSION))
