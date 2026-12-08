import asyncio
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.learning import ActivityAttempt, LessonProgress
from app.database.teacher import TeacherEvent
from test_access_api import authorization, client_for, database, path, sign_in


def test_visual_student_flow_evidence_and_isolation(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"discovery_student_flow": True})
    stages = ("ai-around-me", "human-vs-ai", "responsible-ai", "explorer-challenge")

    async def scenario():
        async with client_for(settings, base_url="http://127.0.0.1") as client:
            student = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other = authorization((await sign_in(client, beta, "student"))["session_token"])
            base = path(alpha, "learning/discovery/v1")
            assert (await client.post(f"{base}/{stages[1]}", headers=student, json={"command": "start"})).status_code == 403
            assert (await client.post(f"{base}/{stages[0]}", headers=teacher, json={"command": "start"})).status_code == 403
            assert (await client.post(f"{base}/{stages[0]}", headers=other, json={"command": "start"})).status_code in (401, 403)
            assert (await client.post(path(alpha, "learning/discovery-preview/v1/ai-around-me"),
                                      headers=student, json={"command": "start"})).status_code == 404
            for stage in stages:
                url = f"{base}/{stage}"

                async def request(body):
                    response = await client.post(url, headers=student, json=body)
                    assert response.status_code == 200, response.text
                    return response.json()

                state = await request({"command": "start"})
                assert state["preview"] is False
                for _ in range(24):
                    if state["complete"]:
                        break
                    step = state["step"]
                    event = {"event": str(uuid4()), "revision": state["revision"], "command": "next"}
                    if step.get("cards") and not step.get("practiceResult"):
                        chosen = ([] if not step["cards"][0].get("options") else
                                  [card["options"][0]["id"] for card in step["cards"]])
                        event.update(command="answer", value=",".join(chosen))
                        if stage == stages[0]:
                            state = await request(event)
                            assert await request(event) == state
                            event.update(event=str(uuid4()), revision=state["revision"])
                    elif step.get("canExplain") and not step["practiceResult"].get("explanations"):
                        event.update(command="explain")
                    elif step.get("options") and not step.get("interest"):
                        event.update(command="answer", value=step["options"][0]["id"])
                    state = await request(event)
                    assert await request({"command": "resume"}) == state
                assert state["complete"] and state["mastery"] is None and state["progression"] is False
                result = (await client.get(f"{url}/evidence", headers=student)).json()
                assert result["lessonId"] == stage and result["completed"]
                assert all("answer" not in item and "correct" not in item
                           for item in result["events"] if item["activityType"] == "independent-assessment")

            room = alpha.classroom_ids[0]
            switched = await client.post(
                path(alpha, "auth/session/classroom"), headers=teacher, json={"classroom_id": str(room)},
            )
            assert switched.status_code == 200
            report = await client.get(
                path(alpha, f"teacher/classrooms/{room}/dashboard"),
                headers=authorization(switched.json()["session_token"]),
            )
            assert report.status_code == 200
            learner = report.json()["students"][0]
            assert learner["completed"] == len(stages) and learner["mastery_recorded"] == 0
            assert all(lesson["mastery"] is None for lesson in learner["lessons"])
            # The lesson committed the request before the student reopens the map.
            pending, = report.json()["controls"]["pending"]
            assert pending["scope"] == "world" and pending["to_world"] == "visual_intelligence"
            assert pending["completed_stations"] == pending["total_stations"] == len(stages)

    try:
        asyncio.run(scenario())
        with Session(engine) as db:
            rows = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.correct.is_not(None))))
            practice = [r for r in rows if r.response.get("activityType") == "practice" and r.item.startswith("da01")]
            assert len(practice) == 12
            assert sum(bool(r.response["assistance"]) for r in practice) == 6
            reasons = [r for r in rows if r.response.get("part") == "reason"]
            assert len(reasons) == 6 and all(r.response["subskillId"] and r.response["independent"] for r in reasons)
            assert len({r.item for r in reasons}) == 6
    finally:
        # The fixture downgrades this disposable database. The migration guards
        # against rolling back a database which holds actual visual evidence.
        with Session(engine) as db, db.begin():
            db.execute(delete(TeacherEvent).where(TeacherEvent.payload["scope"].astext == "world"))
            db.execute(delete(LessonProgress).where(LessonProgress.visual_plan.is_not(None)))
