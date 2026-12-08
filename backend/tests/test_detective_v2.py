import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.detective_v2 import ACTIVITY, VERSION, content
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import EnrollmentCode, School
from app.services.access import enrollment_digest
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401


def test_t11_v2_content_manifest_is_complete_and_versioned():
    data = content()
    assert data["version"] == VERSION == "t11-v2-proposal.1"
    assert data["world"] == "ai_detective"
    assert {key: len(value) for key, value in data["byStage"].items()} == {
        "science": 6, "visual": 6, "numbers": 6,
    }
    assert len({scenario["id"] for scenarios in data["byStage"].values() for scenario in scenarios}) == 18
    assert data["mapping"]["status"] == "draft"


def test_t11_v2_authenticated_journey_persists_and_isolates_evidence(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"detective_v2_student_flow": True})
    second_class_code = "T11-SECOND-CLASS-SYNTHETIC"
    with Session(engine) as db, db.begin():
        school_id = db.scalar(select(School.id).where(School.slug == alpha.slug))
        db.add(EnrollmentCode(
            school_id=school_id,
            classroom_id=alpha.classroom_ids[1],
            code_digest=enrollment_digest(settings.access_key(), school_id, second_class_code),
            created_at=datetime.now(UTC),
            expires_at=datetime.now(UTC) + timedelta(hours=1),
        ))

    async def scenario():
        async with client_for(settings) as client:
            student = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = authorization((await sign_in(client, alpha, "teacher"))["session_token"])
            other_school = authorization((await sign_in(client, beta, "student"))["session_token"])
            other_class_response = await client.post(
                path(alpha, "auth/student/register"),
                json={"username": "second-room-student", "password": "synthetic safe passphrase", "classroom_code": second_class_code},
            )
            assert other_class_response.status_code == 201, other_class_response.text
            other_class = authorization(other_class_response.json()["session_token"])

            base = path(alpha, "learning")
            world_url = f"{base}/worlds"
            teacher_map = await client.get(world_url, headers=student)
            assert teacher_map.status_code == 200
            detective_world = next(item for item in teacher_map.json()["worlds"] if item["id"] == "ai_detective")
            assert [item["id"] for item in detective_world["lessons"]] == [
                "t11v2-science", "t11v2-visual", "t11v2-numbers", "t11v2-secret",
            ]
            assert [item["playable"] for item in detective_world["lessons"]] == [True, True, True, False]

            station_path = f"{base}/detective/v2/stations/science"
            problem(await client.post(station_path, headers=teacher, json={"command": "start"}), 403, "ACCESS_DENIED")
            cross_school = await client.post(station_path, headers=other_school, json={"command": "start"})
            assert cross_school.status_code in {401, 403, 404}
            assert cross_school.json()["code"] in {"ACCESS_DENIED", "INVALID_SESSION"}
            problem(await client.post(f"{base}/detective/v2/secret", headers=student, json={"command": "open"}), 403, "PREREQUISITES_REQUIRED")

            state_response = await client.post(station_path, headers=student, json={"command": "start"})
            assert state_response.status_code == 200, state_response.text
            state = state_response.json()
            cross_class = await client.post(station_path, headers=other_class, json={"command": "resume"})
            problem(cross_class, 404, "PROGRESS_NOT_FOUND")
            first = content()["byStage"]["science"][0]
            assert state["curriculumVersion"] == VERSION and state["mastery"] is None
            assert set(state["current"]) == {"id", "claim", "mode"}
            assert first["source"] not in str(state)
            assert "verdict" not in state and "source" not in state and "gradingKey" not in state
            assert first["feedback"] not in str(state)

            async def send(stage, command, value=None, *, repeat=False):
                nonlocal state
                data = {"command": command, "revision": state["revision"], "event": str(uuid4())}
                if value is not None:
                    data["value"] = value
                url = f"{base}/detective/v2/stations/{stage}"
                response = await client.post(url, headers=student, json=data)
                assert response.status_code == 200, response.text
                next_state = response.json()
                if repeat:
                    replay = await client.post(url, headers=student, json=data)
                    assert replay.status_code == 200 and replay.json() == next_state
                state = next_state
                return data, response, next_state

            _, _, state = await send("science", "reveal")
            assert state["revealed"] and set(state["current"]) >= {"alt", "evidence", "options"}
            assert "verdict" not in state["current"] and "source" not in state["current"]
            invalid = await client.post(station_path, headers=student, json={
                "command": "answer", "value": "not-a-verdict", "event": str(uuid4()), "revision": state["revision"],
            })
            problem(invalid, 422, "INVALID_ACTIVITY_RESPONSE")

            for stage in ("science", "visual", "numbers"):
                url = f"{base}/detective/v2/stations/{stage}"
                if stage != "science":
                    started = await client.post(url, headers=student, json={"command": "start"})
                    assert started.status_code == 200, started.text
                    state = started.json()
                authored = content()["byStage"][stage]
                for index, item in enumerate(authored):
                    if not state["revealed"]:
                        _, _, state = await send(stage, "reveal")
                    assert state["current"]["id"] == item["id"]
                    assert "verdict" not in state["current"] and "source" not in state["current"]
                    if item.get("tool") == "compare":
                        assert "ruler" == state["current"]["mode"]
                    if item.get("tool") == "clock":
                        assert "clock" == state["current"]["mode"]
                    if stage == "science" and index == 0:
                        wrong = next(option["id"] for option in state["current"]["options"] if option["id"] != item["verdict"])
                        _, _, state = await send(stage, "answer", wrong, repeat=True)
                        assert state["feedback"]["kind"] == "retry" and not state["solved"]
                        assert item["feedback"] not in state["feedback"]["message"]
                        resumed = await client.post(url, headers=student, json={"command": "resume"})
                        assert resumed.status_code == 200 and resumed.json() == state
                        _, _, state = await send(stage, "next")
                        assert state["index"] == 1
                        continue
                    _, _, state = await send(stage, "answer", item["verdict"])
                    assert state["solved"] and state["feedback"]["kind"] == "correct"
                    _, _, state = await send(stage, "next")
                assert state["complete"] and state["mastery"] is None
                result = await client.get(f"{url}/result", headers=student)
                assert result.status_code == 200, result.text
                record = result.json()
                assert record["curriculumVersion"] == VERSION
                assert record["lessonCompleted"] and record["mastery"] is None
                assert len(record["attempts"]) == 6
                if stage == "science":
                    assert record["attempts"][0]["correct"] is False
                assert all(attempt["correct"] is not None for attempt in record["attempts"])

            secret_url = f"{base}/detective/v2/secret"
            unopened = await client.post(secret_url, headers=student, json={"command": "resume"})
            assert unopened.status_code == 200 and unopened.json()["unlocked"] and not unopened.json()["opened"]
            opened = await client.post(secret_url, headers=student, json={"command": "open"})
            assert opened.status_code == 200 and opened.json()["scored"] is False
            assert opened.json()["mastery"] is None and len(opened.json()["messages"]) == 5
            replay = await client.post(secret_url, headers=student, json={"command": "open"})
            assert replay.json() == opened.json()

    try:
        asyncio.run(scenario())

        with Session(engine) as db:
            rows = list(db.scalars(select(ActivityAttempt).where(ActivityAttempt.activity == ACTIVITY)))
            assert rows and all(row.response["curriculumVersion"] == VERSION for row in rows)
            assert all(row.response["independent"] for row in rows if row.correct is not None)
            assert all(row.correct is None or isinstance(row.correct, bool) for row in rows)
            assert any(row.correct is False and row.response.get("attemptNumber") == 1 for row in rows)
            assert all(row.response.get("recordedAt") for row in rows)
            lesson_rows = list(db.scalars(select(LessonProgress).where(LessonProgress.release == VERSION)))
            assert len(lesson_rows) == 4 and all(row.completed for row in lesson_rows)
    finally:
        with Session(engine) as db, db.begin():
            db.execute(delete(LessonProgress).where(LessonProgress.release == VERSION))
