"""Exercise the classroom gate with real PostgreSQL and synthetic T01 identities."""

import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401
from test_teacher_dashboard import teacher_for_classroom

from app.database.learning import LessonProgress
from app.database.micro_challenges import MicroAssignment
from app.database.models import ClassroomMembership
from app.database.teacher import TeacherEvent
from app.services.journey_rewards import WORLDS


def save_test_completion(engine, member_id, world):
    with Session(engine) as db, db.begin():
        member = db.get(ClassroomMembership, member_id)
        db.execute(insert(LessonProgress).values([
            dict(school_id=member.school_id, classroom_id=member.classroom_id,
                 membership_id=member.id, lesson=lesson, release="1.0.0",
                 scene="complete", revision=1, completed=True)
            for lesson in WORLDS[world].stations
        ]).on_conflict_do_update(
            index_elements=["school_id", "membership_id", "lesson"], set_={"completed": True},
        ))


def test_world_decisions_unlock_only_the_named_learner(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={
        "discovery_student_flow": True, "vision_student_flow": True, "language_student_flow": True,
        "detective_v2_student_flow": True, "prompt_lab_v2_student_flow": True,
    })
    room, other_room = alpha.classroom_ids
    learning = path(alpha, "learning")
    teacher_api = path(alpha, f"teacher/classrooms/{room}")

    async def scenario():
        async with client_for(settings, base_url="http://127.0.0.1") as client:
            first = await sign_in(client, alpha, "student")
            second = await client.post(path(alpha, "auth/student/register"), json={
                "username": "second-learner", "password": "Synthetic phrase 123!",
                "classroom_code": alpha.classroom_code,
            })
            assert second.status_code == 201
            second = second.json()
            a, b = (authorization(user["session_token"]) for user in (first, second))
            ids = [UUID(user["membership_id"]) for user in (first, second)]
            teacher = await teacher_for_classroom(client, alpha, room)
            other_class = await teacher_for_classroom(client, alpha, other_room)
            other_school = await teacher_for_classroom(client, beta, beta.classroom_ids[0])

            async def roadmap(headers):
                response = await client.get(f"{learning}/worlds", headers=headers)
                assert response.status_code == 200, response.text
                return response.json()

            async def dashboard():
                response = await client.get(teacher_api + "/dashboard", headers=teacher)
                assert response.status_code == 200, response.text
                return response.json()["controls"]

            async def decision(request, outcome="approved", *, headers=teacher, event=None):
                return await client.post(
                    f"{teacher_api}/approvals/{request}/decision", headers=headers,
                    json={"decision": outcome, "decision_id": str(event or uuid4())},
                )

            vision = f"{learning}/lessons/how-ai-sees/start"
            assert [world["access"] for world in (await roadmap(a))["worlds"]] == [
                "open", "locked", "locked", "locked", "locked",
            ]
            for endpoint, data in [
                (vision, None),
                (f"{learning}/language/v1/journey", {"command": "resume"}),
                (f"{learning}/language/v1/ll-01", {"command": "start"}),
                (f"{learning}/language/v1/patterns", {"command": "start"}),
                (f"{learning}/language/v1/ll-transfer", {"command": "start"}),
                (f"{learning}/detective/v2/stations/science", {"command": "start"}),
                (f"{learning}/detective/v2/secret", {"command": "open"}),
                (f"{learning}/prompt-lab/v2/stations/different-prompts", {"command": "start"}),
            ]:
                problem(await client.post(endpoint, headers=a, json=data), 403, "WORLD_PREREQUISITES_REQUIRED")

            # Grade a real optional challenge to exercise the teacher's evidence projection.
            assigned = await client.post(f"{learning}/micro/skills/DA-01/next", headers=a, json={})
            assert assigned.status_code == 200
            challenge = assigned.json()["id"]
            with Session(engine) as db:
                answers = db.get(MicroAssignment, UUID(challenge)).scoring["answer"]
            graded = await client.post(f"{learning}/micro/assignments/{challenge}/attempts", headers=a,
                                       json={"event": str(uuid4()), "answers": answers})
            assert graded.status_code == 200
            assert graded.json()["independent_observations"] == 1

            # Model two existing learners whose Discovery work predates the approval feature.
            for member_id in ids:
                save_test_completion(engine, member_id, "discover_ai")
            snapshots = await asyncio.gather(roadmap(a), roadmap(a), roadmap(b))
            for snapshot in snapshots:
                assert snapshot["worlds"][1]["access"] == "pending"
                assert all(not node["playable"] for node in snapshot["worlds"][1]["lessons"])
                assert snapshot["achievements"]["collectibles"][0]["earned"]
            pending = (await dashboard())["pending"]
            assert len(pending) == 2
            by_learner = {request["student_id"]: request for request in pending}
            request_a, request_b = (by_learner[str(member_id)] for member_id in ids)
            assert request_a["assessment_skills"][0]["independent_observations"] == 1
            assert request_a["completed_stations"] == request_a["total_stations"] == 4
            assert request_b["assessment_skills"] == []
            problem(await client.post(vision, headers=a), 403, "TEACHER_APPROVAL_REQUIRED")
            assert (await decision(request_a["id"], headers=a)).status_code == 403
            assert (await decision(request_a["id"], headers=other_class)).status_code == 404
            assert (await decision(request_a["id"], headers=other_school)).status_code == 401

            replay_id = uuid4()
            outcomes = await asyncio.gather(
                decision(request_a["id"], event=replay_id), decision(request_a["id"], event=replay_id),
            )
            assert [response.status_code for response in outcomes] == [200, 200]
            assert (await client.post(vision, headers=a)).status_code == 200
            problem(await client.post(vision, headers=b), 403, "TEACHER_APPROVAL_REQUIRED")
            assert (await decision(request_b["id"], "rejected")).status_code == 200
            assert (await roadmap(b))["worlds"][1]["access"] == "rejected"
            problem(await client.post(vision, headers=b), 403, "TEACHER_APPROVAL_REJECTED")
            problem(await decision(request_b["id"]), 409, "ALREADY_DECIDED")
            assert not (await dashboard())["pending"]

            for source, target in zip(
                ("visual_intelligence", "language_lab", "ai_detective"),
                ("language_lab", "ai_detective", "prompt_lab"), strict=True,
            ):
                save_test_completion(engine, ids[0], source)
                locked = next(world for world in (await roadmap(a))["worlds"] if world["id"] == target)
                assert locked["access"] == "pending"
                request, = (await dashboard())["pending"]
                assert request["from_world"] == source and request["to_world"] == target
                assert (await decision(request["id"])).status_code == 200
            assert all(world["access"] == "open" for world in (await roadmap(a))["worlds"])
            # Re-authentication rebuilds access from the recorded decisions.
            returned = authorization((await sign_in(client, alpha, "student"))["session_token"])
            assert (await roadmap(returned))["worlds"][-1]["access"] == "open"
            assert (await roadmap(b))["worlds"][2]["access"] == "locked"
            audit = (await dashboard())["audit"]
            assert sum(event["kind"] == "approval-requested" for event in audit) == 5
            assert sum(event["kind"] == "approval-approved" for event in audit) == 4
            assert sum(event["kind"] == "approval-rejected" for event in audit) == 1
            return ids

    try:
        learner_a, learner_b = asyncio.run(scenario())
        with engine.begin() as db:
            role = db.exec_driver_sql("""
                SELECT role.rolname FROM pg_policy AS policy
                JOIN pg_roles AS role ON role.oid = ANY(policy.polroles)
                WHERE policy.polrelid = 'lubna.lesson_progress'::regclass
                  AND policy.polname = 'preview_only_delete_guard'
            """).scalar_one()
            quoted = engine.dialect.identifier_preparer.quote(role)
            db.exec_driver_sql(f"GRANT USAGE ON SCHEMA lubna TO {quoted}")
            db.exec_driver_sql(f"GRANT SELECT ON lubna.schools, lubna.classroom_memberships TO {quoted}")
            db.exec_driver_sql(f"SET LOCAL ROLE {quoted}")
            db.execute(text("SELECT set_config('lubna.school_slug', :slug, true)"), {"slug": alpha.slug})
            db.execute(text("SELECT set_config('lubna.progression_membership', :id, true)"), {"id": str(learner_a)})
            visible = db.exec_driver_sql("SELECT DISTINCT payload->>'student_id' FROM lubna.teacher_events").scalars().all()
            assert visible == [str(learner_a)]
            school_id = db.scalar(select(ClassroomMembership.school_id).where(ClassroomMembership.id == learner_a))
            with pytest.raises(ProgrammingError), db.begin_nested():
                db.execute(insert(TeacherEvent).values(
                    school_id=school_id, classroom_id=room, event_id=uuid4(),
                    kind="approval-requested", payload={"scope": "world", "student_id": str(learner_b),
                                                       "from_world": "prompt_lab", "to_world": "other"},
                ))
    finally:
        # The migration preserves real history on downgrade. This fixture is disposable.
        with Session(engine) as db, db.begin():
            db.execute(delete(TeacherEvent).where(TeacherEvent.payload["scope"].astext == "world"))
            db.execute(delete(LessonProgress).where(LessonProgress.visual_plan.is_not(None)))
