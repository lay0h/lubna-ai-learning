import asyncio
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.language_final import (
    ACTIVITY,
    JOURNEY_ACTIVITY,
    JOURNEY_VERSION,
    LESSON,
    VERSION,
    assign,
    curated,
    load,
)
from app.api.language_lab import LESSON as LL01, VERSION as LL01_VERSION, WORLD
from app.api.language_context import LESSON as LL03, VERSION as LL03_VERSION
from app.api.language_library import LESSON as LL02, VERSION as LL02_VERSION
from app.api.language_lab import LL04_VERSION
from app.api.learning import release
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import Account, ClassroomMembership, School
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_final_bank_is_balanced_and_assignment_is_fresh():
    bank = load("server-review/question_bank.draft.json")
    assert len(bank) == 16
    assert len(curated()) == 6
    assigned = assign([])
    assert len(assigned) == 4
    assert {item["strand"] for item in assigned} == {item["id"] for item in load("content/lesson.json")["round"]["strands"]}
    assert len({item["id"] for item in assigned}) == 4
    assert all("correct_option_id" not in item and "rationale_ar" not in item for item in assigned)
    used = [type("Prior", (), {"response": {"assignedItems": [item["id"] for item in assigned]}})()]
    fresh = assign(used)
    assert len(fresh) == 4
    assert not ({item["id"] for item in assigned} & {item["id"] for item in fresh})
    exhausted = [type("Prior", (), {"response": {"assignedItems": [item["id"] for item in bank]}})()]
    assert assign(exhausted) == []


def test_final_journey_is_authorized_persistent_and_server_scored(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"language_student_flow": True})
    bank = {item["id"]: item for item in load("server-review/question_bank.draft.json")}
    keys = load("server-review/answer_key.protected.json")

    async def scenario():
        async with client_for(settings) as client:
            student_login = await sign_in(client, alpha, "student")
            student = authorization(student_login["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            url = path(alpha, "learning/language/v1/ll-transfer")
            journey_url = path(alpha, "learning/language/v1/journey")

            assert (await client.post(url, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=other, json={"command": "start"})).status_code in {401, 403}
            assert (await client.post(url, headers=student, json={"command": "start"})).status_code == 403
            opening = (await client.post(journey_url, headers=student, json={"command": "resume"})).json()
            assert opening["showPicker"] is True and opening["selected"] is None
            assert opening["intro"] == "هلا! اسألني سؤال."
            assert len(opening["questions"]) == 6
            assert all("answer" not in item for item in opening["questions"])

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
                    LessonProgress(id=uuid4(), school_id=school_id, classroom_id=member.classroom_id,
                                   membership_id=member.id, lesson="prediction", release=LL04_VERSION,
                                   scene="complete", completed=True, revision=1),
                ])

            world = next(world for world in release()["worlds"] if world["id"] == WORLD)
            catalog = (await client.get(path(alpha, "learning/worlds"), headers=student)).json()
            visible = next(entry for entry in catalog["worlds"] if entry["id"] == WORLD)
            assert [node["title"] for node in visible["lessons"]] == [
                "كيف أقرأ كلامك؟", "كيف تعلمت الكلام؟", "كيف أعرف وش تقصد؟", "كيف أرد عليك؟", "الحين عرفت سري!",
            ]
            assert visible["lessons"][4]["id"] == "ll-transfer" and visible["lessons"][4]["playable"]

            entry = (await client.post(journey_url, headers=student, json={"command": "resume"})).json()
            assert entry["legacyPicker"] is True and entry["selected"] is None
            assert len(entry["questions"]) == 6 and entry["sourceVersion"] == VERSION
            assert all("answer" not in item for item in entry["questions"])
            starter_id = "moon"
            selection_event = uuid4()
            selection = {"command": "select-starter", "value": starter_id,
                         "revision": entry["revision"], "event": str(selection_event)}
            selected = await client.post(journey_url, headers=student, json=selection)
            assert selected.status_code == 200, selected.text
            selected_state = selected.json()
            assert selected_state["selected"] == {"id": starter_id, "question": curated()[starter_id]["question_ar"]}
            assert "answer" not in selected_state["selected"]
            assert (await client.post(journey_url, headers=student, json=selection)).json() == selected_state

            state_response = await client.post(url, headers=student, json={"command": "start"})
            assert state_response.status_code == 200, state_response.text
            state = state_response.json()
            assert state["experience"] == "ll05-final" and state["version"] == VERSION
            assert state["starter"] == {"id": starter_id, "question": curated()[starter_id]["question_ar"]}
            assert state["mastery"] is None and state["complete"] is False
            assert "اخترنا سؤالًا" in state["steps"][0]["dialogue"]
            locked_starter = await client.post(journey_url, headers=student,
                json={"command": "select-starter", "value": "birds",
                      "revision": selected_state["revision"], "event": str(uuid4())})
            assert locked_starter.status_code == 409

            async def send(command, value=None, event=None):
                nonlocal state
                event = event or uuid4()
                payload = {"command": command, "revision": state["revision"], "event": str(event)}
                if value is not None:
                    payload["value"] = value
                response = await client.post(url, headers=student, json=payload)
                assert response.status_code == 200, response.text
                state = response.json()
                duplicate = await client.post(url, headers=student, json=payload)
                assert duplicate.status_code == 200 and duplicate.json() == state
                resumed = await client.post(url, headers=student, json={"command": "resume"})
                assert resumed.status_code == 200 and resumed.json() == state
                return payload

            await send("next")
            assert state["index"] == 1 and state["question"]["number"] == 1
            assert state["question"]["total"] == 4
            assert "id" not in state["question"] and "correct" not in state["question"]
            assert all("correct_option_id" not in option for option in state["question"]["options"])
            assert all(option["id"] not in {value for item in bank.values() for value in
                                             [option["id"] for option in item["options"]]}
                       for option in state["question"]["options"])
            with Session(engine) as db:
                row = db.scalar(select(LessonProgress).where(LessonProgress.lesson == LESSON))
                internal = row.visual_plan["assessment"]
                assert len(internal) == 4 and len({item["strand"] for item in internal}) == 4
                assert row.visual_plan["starterQuestionId"] == starter_id

            forbidden = await client.post(url, headers=student,
                json={"command": "answer", "revision": state["revision"], "event": str(uuid4()),
                      "value": "protected-option-id"})
            assert forbidden.status_code == 422
            for expected in range(1, 5):
                assert state["question"]["number"] == expected
                assert all(option["id"] for option in state["question"]["options"])
                assert "feedback" not in state and "correct" not in state
                await send("answer", state["question"]["options"][0]["id"])
                assert "feedback" not in state and "correct" not in state
            assert state["complete"] is True and state["mastery"] is None
            assert state["starter"]["id"] == starter_id
            assert state["starter"]["answer"] == curated()[starter_id]["answer_ar"]
            assert state["starter"]["answerLabel"] == "إجابة تعليمية جاهزة"
            assert "اللي اخترناه" in state["closing"]
            assert state["award"] == "مستكشف اللغة"
            assert "الحين عرفت كيف أرد عليك" in state["bridge"]

            updated = (await client.get(path(alpha, "learning/worlds"), headers=student)).json()
            after = next(entry for entry in updated["worlds"] if entry["id"] == WORLD)
            assert after["lessons"][4]["state"] == "completed"
            detective = next(entry for entry in updated["worlds"] if entry["id"] == "ai_detective")
            assert all(not node["playable"] for node in detective["lessons"])
            with Session(engine) as db:
                evidence = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity == ACTIVITY)))
                journey_events = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity == JOURNEY_ACTIVITY)))
                assert len(evidence) == 5
                answers = [event for event in evidence if event.response["activityType"] == "independent-assessment"]
                assert len(answers) == 4 and all(event.correct in {True, False} for event in answers)
                assert all(event.response["independent"] is True and event.response["assistance"] == []
                           and event.response["hintCount"] == 0 for event in answers)
                assert len(journey_events) == 1
                assert journey_events[0].response["selectedQuestionId"] == starter_id
                assert journey_events[0].response["sourceVersion"] == VERSION

            # A completed run cannot be replayed with the same four items.
            await send("restart")
            await send("next")
            assert state["reviewNeeded"] is False
            with Session(engine) as db:
                row = db.scalar(select(LessonProgress).where(LessonProgress.lesson == LESSON))
                assert not ({item["id"] for item in internal} & {item["id"] for item in row.visual_plan["assessment"]})

    try:
        asyncio.run(scenario())
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.lesson.in_([LESSON, "language-journey"])))
