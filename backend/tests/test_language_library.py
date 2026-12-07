import asyncio
from uuid import uuid4
from types import SimpleNamespace

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.language_lab import LESSON as LL01, VERSION as LL01_VERSION
from app.api.language_library import LESSON, analysis, assign, books, load
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import Account, ClassroomMembership, School
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_all_ten_books_match_reference():
    assert {key: analysis(key) for key in books()} == load("reference/expected_analysis.json")
    exposed = [item["id"] for item in load("server-review/question_bank.draft.json") if item["type"] == "independent"]
    assert assign([SimpleNamespace(response={"assignedItems": exposed})]) == []


def test_library_resume_and_independent_evidence(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"language_student_flow": True})

    async def scenario():
        async with client_for(settings) as client:
            student = await sign_in(client, alpha, "student")
            headers = authorization(student["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            url = path(alpha, "learning/language/v1/patterns")
            assert (await client.post(url, headers=headers, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=other, json={"command": "start"})).status_code in {401, 403}
            with Session(engine) as db, db.begin():
                membership = db.scalars(select(ClassroomMembership).join(
                    Account, Account.id == ClassroomMembership.account_id).where(
                    ClassroomMembership.school_id == select(School.id).where(School.slug == alpha.slug).scalar_subquery(), Account.role == "student")).first()
                db.add(LessonProgress(id=uuid4(), school_id=membership.school_id, classroom_id=membership.classroom_id,
                                      membership_id=membership.id, lesson=LL01, release=LL01_VERSION,
                                      scene="complete", completed=True, revision=1))
            response = await client.post(url, headers=headers, json={"command": "start"})
            assert response.status_code == 200, response.text
            state = response.json()
            assert len(state["books"]) == 10

            async def send(command, value=None):
                nonlocal state
                payload = {"command": command, "value": value, "event": str(uuid4()), "revision": state["revision"]}
                response = await client.post(url, headers=headers, json=payload)
                assert response.status_code == 200, response.text
                state = response.json()
                assert (await client.post(url, headers=headers, json=payload)).json() == state
                assert (await client.post(url, headers=headers, json={"command": "resume"})).json() == state

            for _ in range(4):
                for book in ("animals", "space"):
                    await send("choose", book)
                    assert len(state["reader"]) == 20
                await send("next")
                anchor = state["words"][0]
                await send("word", anchor["word"])
                assert [s["id"] for s in state["evidence"]] == anchor["sentence_ids"]
                await send("next")
                await send("word", anchor["word"])
                related = state["related"][0]
                await send("neighbor", related["word"])
                assert len(state["evidence"]) == related["count"]
                await send("next")
                await send("predict", "change")
                await send("compare", "sports")
                await send("guided")
                assert [card["id"] for card in state["comparison"]["cards"]] == ["space", "sports"]
                await send("next")
                for index in range(4):
                    assert state["question"]["number"] == index + 1
                    assert set(state["question"]["options"][0]) == {"id", "text"}
                    await send("answer", state["question"]["options"][0]["id"])
                assert state["complete"] and state["mastery"] is None
                await send("restart")

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            rows = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity == "ll02-library")))
            assessed = [row for row in rows if row.response["independent"]]
            assert len(assessed) == len({row.item for row in assessed}) == 16
            assert any(row.response.get("comparisonBooks") == ["space", "sports"] for row in rows)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.lesson.in_([LESSON, LL01])))
