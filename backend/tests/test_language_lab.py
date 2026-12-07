import asyncio
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.language_lab import LESSON, encode, select_sentences
from app.database.learning import ActivityAttempt, LessonProgress
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_ll01_student_journey(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"language_student_flow": True})
    assert not select_sentences([])[1]
    personalized, matched = select_sentences(["robotics"])
    assert matched and all(item["interest_key_proposed"] == "robots" for item in personalized)

    async def scenario():
        async with client_for(settings) as client:
            user = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            world = next(entry for entry in (await client.get(path(alpha, "learning/worlds"), headers=user)).json()["worlds"]
                         if entry["id"] == "language_lab")
            assert [entry["playable"] for entry in world["lessons"]] == [True, False, False, False, False]
            assert [entry["id"] for entry in world["lessons"]] == ["ll-01", "patterns", "context", "prediction", "ll-transfer"]
            assert [entry["title"] for entry in world["lessons"]] == [
                "كيف أقرأ كلامك؟", "كيف تعلمت الكلام؟", "كيف أعرف وش تقصد؟", "كيف أرد عليك؟", "الحين عرفت سري!",
            ]
            url = path(alpha, "learning/language/v1/ll-01")
            assert (await client.post(url, headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(url, headers=other, json={"command": "start"})).status_code in {401, 403}
            state = (await client.post(url, headers=user, json={"command": "start"})).json()
            assert all("نموذج اللغة" not in scene["companion_ar"] for scene in state["scenes"])
            assert all("instruction_ar" not in scene for scene in state["scenes"])
            raw = await client.post(url, headers=user, json={"command": "next", "value": "not-a-choice"})
            assert raw.status_code == 422

            async def send(command, value=None):
                nonlocal state
                data = {"command": command, "value": value, "event": str(uuid4()), "revision": state["revision"]}
                response = await client.post(url, headers=user, json=data)
                assert response.status_code == 200, response.text
                state = response.json()
                assert (await client.post(url, headers=user, json=data)).json() == state

            async def teach():
                text = state["choices"][0]["text_ar"]
                await send("choose", state["choices"][0]["id"])
                await send("next")
                await send("split")
                assert state["words"] == text.split()
                await send("next")
                await send("tokenize")
                assert state["tokens"] == encode(text)
                await send("next")
                await send("order", "201")
                assert state["orderFeedback"] is False
                await send("order", "012")
                await send("order", "210")
                assert len(state["orders"]) == 2
                await send("next")

            for _ in range(4):
                await teach()
                for index in range(3):
                    assert set(state["question"]) == {"number", "prompt", "options"}
                    assert state["question"]["number"] == index + 1
                    assert all(set(option) == {"id", "text"} for option in state["question"]["options"])
                    loaded = await client.post(url, headers=user, json={"command": "resume"})
                    assert loaded.json() == state
                    await send("answer", state["question"]["options"][0]["id"])
                assert state["complete"] and state["mastery"] is None
                await send("restart")
            await teach()
            assert state["reviewNeeded"] and "question" not in state

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            attempts = list(db.scalars(select(ActivityAttempt)))
            independent = [event for event in attempts if event.response["independent"]]
            assert len(independent) == len({event.item for event in independent}) == 12
            assert all(isinstance(event.correct, bool) for event in independent)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.lesson == LESSON))
