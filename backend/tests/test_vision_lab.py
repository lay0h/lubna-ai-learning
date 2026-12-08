import asyncio
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.learning import release
from app.api.vision_lab import VIRTUAL_RELEASE, asset_plan, resolution_item
from app.database.learning import ActivityAttempt, LessonProgress
from test_access_api import authorization, client_for, database, path, sign_in  # noqa: F401


def test_vi01_integrated_experiments(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"vision_student_flow": True})
    authored = release(VIRTUAL_RELEASE)["lessons"]["how-ai-sees"]
    assert asset_plan(["science"]) == {"exploration": "flask", "challenge": "microscope"}
    assert asset_plan(["nature"]) == {"exploration": "cat", "challenge": "butterfly"}

    async def scenario():
        async with client_for(settings) as client:
            headers = authorization((await sign_in(client, alpha, "student"))["session_token"])
            outsider = authorization((await sign_in(client, beta, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            base = path(alpha, "learning")
            world = next(w for w in (await client.get(f"{base}/worlds", headers=headers)).json()["worlds"]
                         if w["id"] == "visual_intelligence")
            assert [n["alias"] for n in world["lessons"]] == [f"VI-0{n}" for n in range(1, 6)]
            assert [n["playable"] for n in world["lessons"]] == [True, False, False, False, False]
            start = f"{base}/lessons/how-ai-sees/start"
            assert (await client.post(start, headers=teacher)).status_code == 403
            state = (await client.post(start, headers=headers)).json()
            assert state["release"] == VIRTUAL_RELEASE
            assert "correctOptionId" not in str(state) and "answer" not in state["lesson"]["items"][-1]
            target = f"{base}/progress/{state['id']}"
            assert (await client.get(target, headers=outsider)).status_code in {401, 403, 404}

            async def checkpoint(scene):
                nonlocal state
                response = await client.patch(f"{target}/checkpoint", headers=headers,
                                              json={"revision": state["revision"], "scene": scene})
                assert response.status_code == 200, response.text
                state = response.json()

            async def answer(item, value, **extra):
                nonlocal state
                data = {"event": str(uuid4()), "revision": state["revision"], "item": item, "answer": value, **extra}
                response = await client.post(f"{target}/attempts", headers=headers, json=data)
                assert response.status_code == 200, response.text
                assert (await client.post(f"{target}/attempts", headers=headers, json=data)).json() == response.json()
                state = response.json()["progress"]
                return response.json()["correct"]

            assert await answer("through-eyes-warmup", "numbers") is None
            assert (await client.patch(f"{target}/checkpoint", headers=headers,
                                      json={"revision": state["revision"], "scene": "skill-unlocked"})).status_code == 409
            await checkpoint("pixel-discovery")
            await checkpoint("colour-lab")
            for item in authored["items"][:3]:
                assert await answer(item["id"], item["target"])
            assert not state["completed"] and not state["skillCandidate"]
            await checkpoint("resolution")
            with Session(engine) as db:
                plan = db.scalar(select(LessonProgress).where(LessonProgress.release == VIRTUAL_RELEASE)).visual_plan
            resolution = resolution_item(authored["items"][4], plan)
            assert await answer(resolution["id"], resolution["answer"], resolution=16)
            state = (await client.get(target, headers=headers)).json()
            assert state["scene"] == "resolution" and state["itemState"]["resolution-guess"]["lastResolution"] == 16
            await checkpoint("skill-unlocked")
            for item in authored["items"][-3:]:
                wrong = next(option["id"] for option in item["options"] if option["id"] != item["answer"])
                assert await answer(item["id"], wrong) is False
            assert state["completed"] and state["skillCandidate"] is None
            for item in authored["items"][-3:]:
                assert await answer(item["id"], item["answer"])
            assert state["skillCandidate"] == "pixel_vision" and state["mastery"] is None
            result = await client.get(f"{target}/result", headers=headers)
            assert result.status_code == 200, result.text

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            rows = list(db.scalars(select(ActivityAttempt)))
            assert len(rows) == 11
            assert all(row.response["independent"] is (
                row.response["scene"] == "skill-unlocked" and row.response["attemptNumber"] == 1
            ) for row in rows)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.release == VIRTUAL_RELEASE))
