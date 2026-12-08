import asyncio
from uuid import uuid4

from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.learning import block_reason, public_lesson, release, roadmap
from app.database.models import Account, ClassroomMembership, School
from app.services.passwords import hash_password


def test_release_hierarchy_and_packages():
    manifest = release()
    assert len(manifest["worlds"]) == 5
    assert len(manifest["competencyStages"]) == 10
    nodes = [node for world in manifest["worlds"] for node in world["lessons"]]
    keys = {node["id"] for node in nodes}
    assert len(keys) == len(nodes)
    assert all(set(node.get("requires", [])) <= keys for node in nodes)
    assert (
        block_reason({"approval": "major-transition"}, {})
        == "TEACHER_APPROVAL_REQUIRED"
    )
    for key in ("human-vs-ai", "responsible-ai"):
        lesson = manifest["lessons"][key]
        public = public_lesson(lesson)
        assert "threshold" not in public
        for private_item, public_item in zip(lesson["items"], public["items"], strict=True):
            assert public_item["options"] == private_item["options"]
            assert private_item["answer"] in {option["id"] for option in public_item["options"]}
            assert set(public_item) == {"id", "prompt", "options", "hintCount"}
    for lesson in manifest["lessons"].values():
        assert lesson["adapter"] in {"classification", "rgb"}
        assert len({item["id"] for item in lesson["items"]}) == len(lesson["items"])
        assert all("answer" not in item for item in public_lesson(lesson)["items"])


def test_published_activities_persist_and_resume(database):  # noqa: F811
    settings, _, alpha, beta, _ = database

    async def scenario():
        async with client_for(settings) as client:
            student = await sign_in(client, alpha, "student")
            headers = authorization(student["session_token"])
            base = path(alpha, "learning")
            catalog = await client.get(f"{base}/worlds", headers=headers)
            assert catalog.status_code == 200
            assert catalog.json()["worlds"][3]["lessons"][-1]["state"] == "locked"
            problem(
                await client.post(f"{base}/lessons/secret-case/start", headers=headers),
                403,
                "PREREQUISITES_REQUIRED",
            )
            completed = []
            for key, lesson in release()["lessons"].items():
                started = await client.post(
                    f"{base}/lessons/{key}/start", headers=headers
                )
                assert started.status_code == 200, started.text
                progress = started.json()
                resource = f"{base}/progress/{progress['id']}"
                item = lesson["items"][0]
                data = {
                    "event": str(uuid4()),
                    "item": item["id"],
                    "revision": 1,
                    "answer": item.get("answer", item.get("target")),
                }
                problem(
                    await client.post(
                        f"{resource}/attempts", headers=headers, json=data
                    ),
                    409,
                    "INVALID_TRANSITION",
                )
                response = await client.patch(
                    f"{resource}/checkpoint",
                    headers=headers,
                    json={"scene": "practice", "revision": 1},
                )
                assert response.status_code == 200, response.text
                progress = response.json()
                hint_request = {"event": str(uuid4()), "revision": progress["revision"], "item": item["id"]}
                hint_reply = await client.post(f"{resource}/hints", headers=headers, json=hint_request)
                assert hint_reply.status_code == 200
                replayed_hint = await client.post(f"{resource}/hints", headers=headers, json=hint_request)
                assert replayed_hint.json() == hint_reply.json()
                progress = hint_reply.json()["progress"]
                assert progress["itemState"][item["id"]]["hints"] == [item["hint"]]
                if "options" in item:
                    assert progress["lesson"]["items"][0]["options"] == item["options"]
                    problem(
                        await client.post(
                            f"{resource}/attempts",
                            headers=headers,
                            json={**data, "revision": progress["revision"], "answer": "not-an-option"},
                        ),
                        422,
                        "INVALID_ACTIVITY_RESPONSE",
                    )
                if lesson["adapter"] == "rgb":
                    invalid = await client.post(
                        f"{resource}/attempts",
                        headers=headers,
                        json={**data, "answer": [256, 0, 0]},
                    )
                    assert invalid.status_code == 422
                    wrong = await client.post(
                        f"{resource}/attempts", headers=headers,
                        json={**data, "event": str(uuid4()), "revision": progress["revision"], "answer": [0, 0, 0]},
                    )
                    assert wrong.status_code == 200
                    assert not wrong.json()["correct"]
                    progress = wrong.json()["progress"]
                for item in lesson["items"]:
                    data = {
                        "event": str(uuid4()),
                        "item": item["id"],
                        "revision": progress["revision"],
                        "answer": item.get("answer", item.get("target")),
                    }
                    response = await client.post(
                        f"{resource}/attempts", headers=headers, json=data
                    )
                    assert response.status_code == 200, response.text
                    assert response.json()["correct"]
                    progress = response.json()["progress"]
                repeated = await client.post(
                    f"{resource}/attempts", headers=headers, json=data
                )
                assert repeated.json()["progress"]["revision"] == progress["revision"]
                problem(
                    await client.post(
                        f"{resource}/hints", headers=headers,
                        json={"event": data["event"], "item": data["item"], "revision": progress["revision"]},
                    ),
                    409,
                    "EVENT_CONFLICT",
                )
                assert progress["activityCompleted"]
                assert progress["completed"] is (lesson["adapter"] != "rgb")
                assert progress["mastery"] is (
                    True if lesson["adapter"] == "classification" else None
                )
                completed.append((key, progress))
                envelope = (await client.get(f"{resource}/result", headers=headers)).json()
                assert envelope["schemaVersion"] == 1
                assert envelope["activityId"] == lesson["activity"]
                assert envelope["objectiveIds"] == [lesson["objectiveId"]]
                assert envelope["activityCompleted"]
                assert envelope["lessonCompleted"] == progress["completed"]
                assert envelope["evidenceKind"] == ("practice" if lesson["adapter"] == "rgb" else "activity")
                assert len(envelope["hints"]) == 1
                assert len(envelope["attempts"]) == len(lesson["items"]) + (
                    lesson["adapter"] == "rgb"
                )
                assert all(entry["recordedAt"] for entry in envelope["attempts"] + envelope["hints"])
            teacher = await sign_in(client, alpha, "teacher")
            problem(
                await client.get(
                    f"{base}/worlds", headers=authorization(teacher["session_token"])
                ),
                403,
                "ACCESS_DENIED",
            )
            problem(
                await client.get(path(beta, "learning/worlds"), headers=headers),
                401,
                "INVALID_SESSION",
            )
            await client.delete(path(alpha, "auth/session"), headers=headers)
            problem(
                await client.get(
                    f"{base}/progress/{completed[0][1]['id']}/result", headers=headers
                ),
                401,
                "INVALID_SESSION",
            )
            returning = await sign_in(client, alpha, "student")
            for key, initial in completed:
                resumed = await client.post(
                    f"{base}/lessons/{key}/start",
                    headers=authorization(returning["session_token"]),
                )
                assert resumed.json() == initial

    asyncio.run(scenario())




def test_activity_evidence_requires_own_membership_and_restricted_school_scope(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    password = "Another synthetic passphrase"
    with Session(engine) as db, db.begin():
        school = db.scalar(select(School).where(School.slug == alpha.slug))
        for username, classroom in zip(("other-student", "other-class"), alpha.classroom_ids, strict=True):
            account = Account(
                school_id=school.id, username=username, username_key=username,
                role="student", display_name=username, password_hash=hash_password(password),
            )
            db.add(account)
            db.flush()
            db.add(ClassroomMembership(
                school_id=school.id, classroom_id=classroom, account_id=account.id, role="student",
            ))

    async def scenario():
        async with client_for(settings) as client:
            owner = authorization((await sign_in(client, alpha, "student"))["session_token"])
            base = path(alpha, "learning")
            started = await client.post(f"{base}/lessons/ai-around-me/start", headers=owner)
            resource = f"{base}/progress/{started.json()['id']}"
            await client.patch(f"{resource}/checkpoint", headers=owner, json={"scene": "practice", "revision": 1})
            hint = await client.post(f"{resource}/hints", headers=owner, json={
                "event": str(uuid4()), "revision": 2, "item": release()["lessons"]["ai-around-me"]["items"][0]["id"],
            })
            assert hint.status_code == 200
            for username in ("other-student", "other-class"):
                signed = await client.post(path(alpha, "auth/session"), json={
                    "role": "student", "username": username, "password": password,
                })
                assert signed.status_code == 200
                headers = authorization(signed.json()["session_token"])
                problem(await client.get(f"{resource}/result", headers=headers), 404, "PROGRESS_NOT_FOUND")
                problem(await client.get(resource, headers=headers), 404, "PROGRESS_NOT_FOUND")

    asyncio.run(scenario())

    # This role and its grants disappear with the verification transaction.
    with engine.connect() as connection:
        transaction = connection.begin()
        try:
            connection.exec_driver_sql("CREATE ROLE t03_test_runtime NOLOGIN NOBYPASSRLS")
            connection.exec_driver_sql("GRANT USAGE ON SCHEMA lubna TO t03_test_runtime")
            connection.exec_driver_sql(
                "GRANT SELECT ON lubna.schools, lubna.lesson_progress, "
                "lubna.activity_attempts, lubna.activity_hints TO t03_test_runtime"
            )
            connection.exec_driver_sql("SET LOCAL ROLE t03_test_runtime")
            for scope, expected in (("", 0), (beta.slug, 0), (alpha.slug, 1)):
                connection.exec_driver_sql("SELECT set_config('lubna.school_slug', %s, true)", (scope,))
                assert connection.exec_driver_sql("SELECT count(*) FROM lubna.lesson_progress").scalar_one() == expected
                assert connection.exec_driver_sql("SELECT count(*) FROM lubna.activity_hints").scalar_one() == expected
            assert not connection.exec_driver_sql(
                "SELECT has_table_privilege(current_user, 'lubna.activity_hints', 'DELETE')"
            ).scalar_one()
        finally:
            transaction.rollback()



def test_review_roadmap_resolves_known_prerequisites_without_publishing_drafts():
    for world in roadmap():
        keys = {node["id"] for node in world["lessons"]}
        for node in world["lessons"]:
            assert set(node.get("requires", [])) <= keys
            if node.get("approval"):
                assert node["id"] not in release()["lessons"]


def test_five_world_roadmap_enforces_gates_before_creating_progress(database):
    from app.database.learning import LessonProgress

    settings, engine, alpha, _, _ = database

    async def scenario():
        async with client_for(settings) as client:
            student = await sign_in(client, alpha, "student")
            headers = authorization(student["session_token"])
            base = path(alpha, "learning")
            response = await client.get(f"{base}/worlds", headers=headers)
            assert response.status_code == 200
            worlds = {world["id"]: world["lessons"] for world in response.json()["worlds"]}
            assert [node["id"] for node in worlds["discover_ai"]] == [
                "ai-around-me", "human-vs-ai", "responsible-ai", "explorer-challenge"
            ]
            assert [node["alias"] for node in worlds["language_lab"]] == [
                "LL-01", "LL-02", "LL-03", "LL-04", "LL-05"
            ]
            gated = [
                node for lessons in worlds.values() for node in lessons
                if node.get("approval") == "curriculum-release"
            ]
            assert {node["id"] for node in gated} >= {
                "explorer-challenge", "ll-01", "ll-transfer", "t11v2-secret", "refine-compare"
            }
            for node in gated:
                assert node["state"] == "locked"
                assert node["playable"] is False
                assert node["reason"] in {"TEACHER_APPROVAL_REQUIRED", "PREREQUISITES_REQUIRED"}
                problem(await client.post(f"{base}/lessons/{node['id']}/start", headers=headers),
                        403, node["reason"])
            for key in ("ai-around-me", "how-ai-sees"):
                response = await client.post(f"{base}/lessons/{key}/start", headers=headers)
                assert response.status_code == 200, response.text

            teacher = await sign_in(client, alpha, "teacher")
            assert (await client.get(f"{base}/worlds",
                                     headers=authorization(teacher["session_token"]))).status_code == 403
    asyncio.run(scenario())

    with Session(engine) as session:
        assert set(session.scalars(select(LessonProgress.lesson))) == {"ai-around-me", "how-ai-sees"}
