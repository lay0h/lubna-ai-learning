import asyncio
import json
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.language_context import LESSON as LL03, VERSION as LL03_VERSION
from app.api.language_lab import WORLD, roadmap
from app.api.language_library import LESSON as LL02, VERSION as LL02_VERSION, books
from app.api.language_prediction import (
    ACTIVITY,
    LESSON,
    VERSION,
    assign,
    conditional_counts,
    corpus_sha256,
    distribution,
    load,
)
from app.api.language_lab import LESSON as LL01, VERSION as LL01_VERSION
from app.api.learning import release
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import Account, ClassroomMembership, School
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_prediction_uses_exact_sentence_local_corpus():
    policy = load("content/prediction_policy.json")
    expected = load("reference/expected_predictions.json")
    assert corpus_sha256() == policy["source_sha256"]
    for book_id, seed in policy["seeds"].items():
        actual = distribution(book_id, seed, 1)
        reference = expected[book_id]["candidates"]
        assert [(item["word"], item["count"]) for item in actual] == [
            (item["word"], item["count"]) for item in reference
        ]
    reply = load("content/simple_experience.json")["reply_demo"]
    assert distribution(reply["book_id"], reply["initial_fragment"], reply["order"])
    assert distribution("sports", "نجم", 1) != distribution("space", "نجم", 1)

    tied = conditional_counts([("a", "حب العلم"), ("b", "حب الفن")], "حب", 1)
    assert [(item["word"], item["count"]) for item in tied] == [("العلم", 1), ("الفن", 1)]
    assert tied[0]["sentenceIds"] == ["a"]
    assert conditional_counts([("a", "تعيش مخلوقات"), ("b", "صغيرة في البحر")], "مخلوقات صغيرة", 2) == []
    assert conditional_counts([("a", "مخلوقات بحرية")], "مخلوقات بحرية", 2)[0]["word"] == "<END>"
    assert conditional_counts([("a", "نجم")], "كلمة غير موجودة", 2) == []


def test_old_prediction_progress_stays_on_its_pinned_lesson():
    content = release()
    world = next(item for item in content["worlds"] if item["id"] == WORLD)
    rows = {
        LL01: SimpleNamespace(completed=True, release=LL01_VERSION),
        LL02: SimpleNamespace(completed=True, release=LL02_VERSION),
        LL03: SimpleNamespace(completed=True, release=LL03_VERSION),
        LESSON: SimpleNamespace(completed=False, release="1.0.0"),
    }
    node = roadmap(world, rows)["lessons"][3]
    assert node["playable"] is True
    assert "presentation" not in node
    assert rows[LESSON].release == "1.0.0"


def test_assessment_uses_only_approved_fresh_items():
    overlay = load("server-review/simple_overlay.protected.json")["assessment"]
    eligible = {item_id for strand in overlay["strands"] for item_id in strand["eligible_item_ids"]}
    assigned = assign([])
    assert len(assigned) == 3
    assert len({item["strandId"] for item in assigned}) == 3
    assert {item["id"] for item in assigned}.issubset(eligible)
    assert all("feedback_ar" not in item and "correct" not in item for item in assigned)
    exhausted = [SimpleNamespace(response={"assignedItems": list(eligible)})]
    assert assign(exhausted) == []


def test_prediction_student_flow_is_authorized_resumable_and_server_scored(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"language_student_flow": True})
    policy = load("content/prediction_policy.json")
    overlay = load("server-review/simple_overlay.protected.json")["assessment"]
    approved_ids = {item_id for strand in overlay["strands"] for item_id in strand["eligible_item_ids"]}
    bank = {item["id"]: item for item in load("server-review/question_bank.draft.json")}
    answer_key = load("server-review/answer_key.protected.json")
    corpus_file = load("content/prediction_policy.json")["source_sha256"]
    assert set(answer_key) == set(bank)
    assert len(approved_ids) == 10
    assert corpus_sha256() == corpus_file

    async def scenario():
        async with client_for(settings) as client:
            student_login = await sign_in(client, alpha, "student")
            student = authorization(student_login["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            url = path(alpha, "learning/language/v1/prediction")

            locked = (await client.post(url, headers=student, json={"command": "start"})).status_code
            assert locked == 403
            assert (await client.post(url, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=other, json={"command": "start"})).status_code in {401, 403}

            with Session(engine) as db, db.begin():
                school_id = db.scalar(select(School.id).where(School.slug == alpha.slug))
                member = db.scalar(select(ClassroomMembership).join(
                    Account, Account.id == ClassroomMembership.account_id).where(
                        ClassroomMembership.school_id == school_id, Account.role == "student"))
                db.add_all([
                    LessonProgress(id=uuid4(), school_id=school_id, classroom_id=member.classroom_id,
                                   membership_id=member.id, lesson=LL01, release=LL01_VERSION,
                                   scene="complete", completed=True, revision=1),
                    LessonProgress(id=uuid4(), school_id=school_id, classroom_id=member.classroom_id,
                                   membership_id=member.id, lesson=LL02, release=LL02_VERSION,
                                   scene="complete", completed=True, revision=1),
                    LessonProgress(id=uuid4(), school_id=school_id, classroom_id=member.classroom_id,
                                   membership_id=member.id, lesson=LL03, release=LL03_VERSION,
                                   scene="complete", completed=True, revision=1),
                ])

            catalog = (await client.get(path(alpha, "learning/worlds"), headers=student)).json()
            world = next(item for item in catalog["worlds"] if item["id"] == WORLD)
            assert world["lessons"][3]["title"] == "كيف أرد عليك؟"
            assert world["lessons"][3]["playable"] is True
            assert world["lessons"][4]["playable"] is False

            state = (await client.post(url, headers=student, json={"command": "start"})).json()
            assert state["experience"] == "ll04-reply" and state["version"] == VERSION
            assert len(state["steps"]) == 4 and state["mastery"] is None
            assert state["roundCount"] == 3

            async def send(command, value=None, event=None):
                nonlocal state
                event = event or uuid4()
                payload = {"command": command, "event": str(event), "revision": state["revision"]}
                if value is not None:
                    payload["value"] = value
                response = await client.post(url, headers=student, json=payload)
                assert response.status_code == 200, response.text
                state = response.json()
                repeated = await client.post(url, headers=student, json=payload)
                assert repeated.status_code == 200 and repeated.json() == state
                resumed = (await client.post(url, headers=student, json={"command": "resume"})).json()
                assert resumed == state
                return event

            for round_number in range(1, 4):
                assert state["roundNumber"] == round_number
                choice = state["options"][-1]
                event = await send("guess", choice)
                assert state["selected"] == choice and state.get("correct") is None
                assert "feedback" not in state
                if round_number < 3:
                    await send("round-next")
            await send("next")
            assert state["index"] == 1
            assert state["selectedBook"] == "sports"
            assert state["bars"] and all(set(row) == {"word", "strength", "accessibleDescription"} for row in state["bars"])
            assert all("count" not in row and "probability" not in row for row in state["bars"])
            assert not any("%" in str(value) for value in state["bars"])
            sports = state["bars"]
            await send("switch-book", "space")
            assert state["selectedBook"] == "space" and state["bars"] != sports
            await send("back")
            assert state["index"] == 0 and state["roundNumber"] == 3
            await send("next")
            await send("switch-book", "sports")
            await send("next")
            assert state["index"] == 2
            assert state["replyTokens"][:2] == ["تعيش", "مخلوقات"]
            assert state["questionText"] == load("content/simple_experience.json")["reply_demo"]["question_ar"]
            assert state["mastery"] is None

            while state["canContinue"]:
                public_counts = distribution("ocean", " ".join(state["replyTokens"][-2:]), 2)
                before = list(state["replyTokens"])
                await send("reply-next")
                if state["replyTokens"] != before:
                    assert state["replyTokens"][-1] == public_counts[0]["word"]
            assert state["stopReason"] in {"end", "no_match", "limit"}
            assert len(state["replyTokens"]) <= 10
            assert state["stopMessage"]
            assert (await client.post(url, headers=student, json={"command": "reply-next", "event": str(uuid4()),
                                                                  "revision": state["revision"]})).status_code == 409
            await send("back")
            assert state["index"] == 1
            await send("next")
            await send("next")
            assert state["index"] == 3 and "question" in state

            for question_number in range(1, 4):
                question = state["question"]
                assert question["number"] == question_number and question["total"] == 3
                assert set(question) == {"number", "total", "prompt", "options"}
                assert all(set(option) == {"id", "text"} for option in question["options"])
                assert "feedback" not in state and "correct" not in state and "answerKey" not in state
                assert not any(token in json.dumps(question, ensure_ascii=False) for token in approved_ids)
                option = question["options"][0]["id"]
                bad = await client.post(url, headers=student, json={"command": "answer", "value": "not-an-option",
                                                                    "event": str(uuid4()), "revision": state["revision"]})
                assert bad.status_code == 422
                await send("answer", option)
                if not state["complete"]:
                    assert state["question"]["number"] == question_number + 1
            assert state["complete"] and state["mastery"] is None
            assert "score" not in state and "correct" not in state

            final_catalog = (await client.get(path(alpha, "learning/worlds"), headers=student)).json()
            final_world = next(item for item in final_catalog["worlds"] if item["id"] == WORLD)
            assert final_world["lessons"][3]["state"] == "completed"
            assert final_world["lessons"][4]["id"] == "ll-transfer"
            assert final_world["lessons"][4]["title"] == "الحين عرفت سري!"
            assert final_world["lessons"][4]["playable"] is True

            with Session(engine) as db:
                school_id = db.scalar(select(School.id).where(School.slug == alpha.slug))
                member = db.scalar(select(ClassroomMembership).join(
                    Account, Account.id == ClassroomMembership.account_id).where(
                        ClassroomMembership.school_id == school_id, Account.role == "student"))
                progress = db.scalar(select(LessonProgress).where(
                    LessonProgress.school_id == school_id, LessonProgress.membership_id == member.id,
                    LessonProgress.lesson == LESSON))
                events = list(db.scalars(select(ActivityAttempt).where(
                    ActivityAttempt.progress_id == progress.id, ActivityAttempt.activity == ACTIVITY)))
                assignments = [item for event in events for item in event.response.get("assignedItems", [])]
                scored = [event for event in events if event.response.get("independent") is True]
                assert len(assignments) == len(set(assignments)) == 3
                assert set(assignments).issubset(approved_ids)
                assert len(scored) == 3 and all(event.correct in {True, False} for event in scored)
                assert all(event.response["corpusSha256"] == corpus_file for event in events)
                assert len(events) == len({event.event_id for event in events})

    try:
        asyncio.run(scenario())
    finally:
        with Session(engine) as db, db.begin():
            school_id = db.scalar(select(School.id).where(School.slug == alpha.slug))
            if school_id:
                member_ids = select(ClassroomMembership.id).where(ClassroomMembership.school_id == school_id)
                db.execute(delete(LessonProgress).where(
                    LessonProgress.school_id == school_id,
                    LessonProgress.membership_id.in_(member_ids),
                    LessonProgress.lesson.in_([LL01, LL02, LL03, LESSON]),
                ))
