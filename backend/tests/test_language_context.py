import asyncio
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.language_context import LESSON, cards, source, spans
from app.api.language_library import LESSON as LL02, VERSION as LL02_VERSION
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import ClassroomMembership, School
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_all_pairs_preserve_source_and_clues():
    for card in cards().values():
        for example in card["examples"]:
            assert source(example) == example["sentence_ar"]
            fragments = spans(example)
            assert "".join(fragment["text"] for fragment in fragments) == source(example)
            assert {fragment["text"] for fragment in fragments if fragment.get("authored")} == set(example["clues_ar"])
            assert len({fragment["id"] for fragment in fragments if "id" in fragment}) == sum(
                "id" in fragment for fragment in fragments
            )


def test_context_flow_and_independent_evidence(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"language_student_flow": True})

    async def scenario():
        async with client_for(settings) as client:
            student = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            url = path(alpha, "learning/language/v1/context")
            assert (await client.post(url, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=other, json={"command": "start"})).status_code in {401, 403}
            assert (await client.post(url, headers=student, json={"command": "start"})).status_code == 403
            with Session(engine) as db, db.begin():
                member = db.scalar(select(ClassroomMembership).where(
                    ClassroomMembership.school_id == select(School.id).where(School.slug == alpha.slug).scalar_subquery(),
                    ClassroomMembership.role == "student",
                ))
                db.add(LessonProgress(id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                                      membership_id=member.id, lesson=LL02, release=LL02_VERSION, scene="complete",
                                      completed=True, revision=1))
            state = (await client.post(url, headers=student, json={"command": "start"})).json()

            async def send(command, value=None):
                nonlocal state
                payload = {"command": command, "value": value, "event": str(uuid4()), "revision": state["revision"]}
                reply = await client.post(url, headers=student, json=payload)
                assert reply.status_code == 200, reply.text
                state = reply.json()
                assert (await client.post(url, headers=student, json=payload)).json() == state
                assert (await client.post(url, headers=student, json={"command": "resume"})).json() == state

            assert [item["sourceId"] for item in state["examples"]] == ["ll02-space-s01", "ll02-sports-s02"]
            for item in state["examples"]:
                await send("inspect", item["id"])
            await send("next")
            await send("card", "ll03-eye")
            await send("example", "eye-b")
            await send("hint")
            multi = next(span for span in state["spans"] if " " in span["text"].strip() and "id" in span)
            await send("clue", multi["id"])
            assert state["feedback"] == "authored"
            alternate = next(span for span in state["spans"] if "id" in span and span["id"] != multi["id"])
            await send("clue", alternate["id"])
            assert state["feedback"] == "reflect" and state["ready"]
            await send("next")
            assert all("meaning" not in example for example in state["examples"])
            await send("predict", "different")
            await send("switch", "eye-b")
            assert all("meaning" in example for example in state["examples"])
            await send("next")
            await send("clarify", "ask")
            assert state["questionText"]
            await send("next")
            denied = await client.post(url, headers=student, json={"command": "hint", "event": str(uuid4()),
                                                                   "revision": state["revision"]})
            assert denied.status_code == 409
            for i in range(4):
                assert state["question"]["number"] == i + 1
                assert all(set(item) == {"id", "text"} for item in state["question"]["options"])
                await send("answer", state["question"]["options"][0]["id"])
            assert state["complete"] and state["mastery"] is None
            catalog = (await client.get(path(alpha, "learning/worlds"), headers=student)).json()
            world = next(world for world in catalog["worlds"] if world["id"] == "language_lab")
            assert world["lessons"][3]["id"] == "prediction" and world["lessons"][3]["playable"]
            assert world["lessons"][4]["id"] == "ll-transfer" and not world["lessons"][4]["playable"]

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            events = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity == "ll03-context")))
            assert sum(event.response["independent"] for event in events) == 4
            assert any(event.response.get("assistance") == ["authored_hint"] for event in events)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.lesson.in_([LESSON, LL02])))
