import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session
from sqlalchemy.sql import text
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

from app.api.learning import release
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.models import ClassroomMembership, School
from app.database.teacher import TeacherEvent


def sample_classroom(engine, school):
    room = school.classroom_ids[0]
    with Session(engine) as db, db.begin():
        member = db.scalar(
            select(ClassroomMembership)
            .join(School, School.id == ClassroomMembership.school_id)
            .where(School.slug == school.slug, ClassroomMembership.role == "student")
        )
        progress = LessonProgress(
            school_id=member.school_id,
            classroom_id=room,
            membership_id=member.id,
            lesson="ai-around-me",
            release="1.0.0",
            scene="practice",
            revision=3,
            completed=True,
        )
        db.add(progress)
        db.flush()
        for offset, item, correct, independent in [
            (1, "question-a", False, True),
            (2, "question-a", True, True),
            (3, "question-b", True, True),
            (4, "private-practice", True, False),
        ]:
            db.add(
                ActivityAttempt(
                    progress_id=progress.id,
                    event_id=uuid4(),
                    school_id=member.school_id,
                    activity="classification",
                    item=item,
                    correct=correct,
                    created_at=datetime.now(UTC) + timedelta(seconds=offset),
                    response={
                        "activityType": "independent-assessment"
                        if independent
                        else "practice",
                        "independent": independent,
                        "answer": "protected-selection",
                    },
                )
            )
        approval = TeacherEvent(
            event_id=uuid4(),
            school_id=member.school_id,
            classroom_id=room,
            kind="approval-requested",
            payload={
                "student_id": str(member.id),
                "skill_id": "ai-literacy",
                "from_level": 2,
                "to_level": 3,
                "reason": "Synthetic request.",
            },
        )
        db.add(approval)
        return approval.event_id


async def teacher_for_classroom(client, school, room):
    issued = await sign_in(client, school, "teacher")
    response = await client.post(
        path(school, "auth/session/classroom"),
        headers=authorization(issued["session_token"]),
        json={"classroom_id": str(room)},
    )
    assert response.status_code == 200, response.text
    return authorization(response.json()["session_token"])


def test_dashboard_reports_only_active_classroom_and_recorded_evidence(database):  # noqa: F811
    settings, engine, alpha, beta, unassigned = database
    sample_classroom(engine, alpha)
    room, second = alpha.classroom_ids

    async def run():
        async with client_for(settings) as client:
            teacher = await teacher_for_classroom(client, alpha, room)
            student = authorization(
                (await sign_in(client, alpha, "student"))["session_token"]
            )
            url = path(alpha, f"teacher/classrooms/{room}/dashboard")
            response = await client.get(url, headers=teacher)
            assert response.status_code == 200, response.text
            body = response.json()
            assert len(body["students"]) == 1
            assert body["summary"]["completed"] == 1
            assert body["summary"]["graded"] == 2
            assert body["summary"]["correct"] == 1
            assert "protected-selection" not in response.text
            assert "private-practice" not in response.text
            assert body["controls"]["pending"][0]["beyond_bounds"] is True
            assert (await client.get(url, headers=student)).status_code == 403
            assert (
                await client.get(
                    path(beta, f"teacher/classrooms/{room}/dashboard"), headers=teacher
                )
            ).status_code == 401
            for denied in (second, unassigned):
                assert (
                    await client.get(
                        path(alpha, f"teacher/classrooms/{denied}/dashboard"),
                        headers=teacher,
                    )
                ).status_code == 404
            switched = await client.post(
                path(alpha, "auth/session/classroom"),
                headers=teacher,
                json={"classroom_id": str(second)},
            )
            assert switched.status_code == 200
            target = await client.get(
                path(alpha, f"teacher/classrooms/{second}/dashboard"),
                headers=authorization(switched.json()["session_token"]),
            )
            assert target.status_code == 200
            assert target.json()["students"] == []

    asyncio.run(run())


def test_classroom_checkpoint_student_completion_and_teacher_decision(database):  # noqa: F811
    settings, engine, school, _, _ = database
    room = school.classroom_ids[0]
    lesson_key = "ai-around-me"
    with Session(engine) as db, db.begin():
        learner = db.scalars(
            select(ClassroomMembership)
            .join(School, School.id == ClassroomMembership.school_id)
            .where(School.slug == school.slug, ClassroomMembership.role == "student")
        ).one()
        request = TeacherEvent(
            event_id=uuid4(), school_id=learner.school_id, classroom_id=room,
            kind="approval-requested",
            payload={
                "student_id": str(learner.id), "skill_id": "ai-literacy",
                "from_level": 1, "to_level": 2, "reason": "Synthetic checkpoint review.",
            },
        )
        db.add(request)
        approval_id = request.event_id

    async def run():
        async with client_for(settings) as client:
            teacher = await teacher_for_classroom(client, school, room)
            student = authorization((await sign_in(client, school, "student"))["session_token"])
            dashboard = path(school, f"teacher/classrooms/{room}/dashboard")
            before = await client.get(dashboard, headers=teacher)
            assert before.status_code == 200
            assert before.json()["summary"]["completed"] == 0

            started = await client.post(path(school, f"learning/lessons/{lesson_key}/start"), headers=student)
            assert started.status_code == 200
            resource = path(school, f"learning/progress/{started.json()['id']}")
            entered = await client.patch(
                f"{resource}/checkpoint", headers=student,
                json={"scene": "practice", "revision": started.json()["revision"]},
            )
            assert entered.status_code == 200
            progress = entered.json()
            for item in release()["lessons"][lesson_key]["items"]:
                reply = await client.post(f"{resource}/attempts", headers=student, json={
                    "item": item["id"], "answer": item["answer"],
                    "event": str(uuid4()), "revision": progress["revision"],
                })
                assert reply.status_code == 200
                progress = reply.json()["progress"]
            assert progress["completed"]

            decision_route = path(school, f"teacher/classrooms/{room}/approvals/{approval_id}/decision")
            decision = {"decision": "approved", "decision_id": str(uuid4()), "note": "Reviewed checkpoint."}
            assert (await client.post(decision_route, headers=teacher, json=decision)).status_code == 200
            teacher_returning = await teacher_for_classroom(client, school, room)
            report = await client.get(dashboard, headers=teacher_returning)
            assert report.status_code == 200
            assert report.json()["summary"]["completed"] == 1
            assert report.json()["summary"]["mastered"] == 1
            assert report.json()["summary"]["mastery_recorded"] == 1
            controls = report.json()["controls"]
            assert controls["pending"] == []
            assert sum(event["kind"] == "approval-approved" for event in controls["audit"]) == 1
            student_returning = authorization((await sign_in(client, school, "student"))["session_token"])
            resumed = await client.get(resource, headers=student_returning)
            assert resumed.status_code == 200
            assert resumed.json()["completed"]
            assert (await client.get(dashboard, headers=student_returning)).status_code == 403

    asyncio.run(run())


def test_teacher_events_rls_with_runtime_role(database):  # noqa: F811
    _, engine, alpha, beta, _ = database
    sample_classroom(engine, alpha)
    sample_classroom(engine, beta)
    with engine.begin() as connection:
        runtime = connection.exec_driver_sql(
            "SELECT role.rolname FROM pg_policy AS policy "
            "JOIN pg_roles AS role ON role.oid = ANY(policy.polroles) "
            "WHERE policy.polrelid = 'lubna.lesson_progress'::regclass "
            "AND policy.polname = 'preview_only_delete_guard'"
        ).scalar_one()
        room, other_room = alpha.classroom_ids
        membership_id = connection.scalar(
            select(ClassroomMembership.id).where(
                ClassroomMembership.classroom_id == room,
                ClassroomMembership.role == "teacher",
            )
        )
        connection.exec_driver_sql(
            f"GRANT USAGE ON SCHEMA lubna TO {engine.dialect.identifier_preparer.quote(runtime)}"
        )
        connection.exec_driver_sql(
            "GRANT SELECT ON lubna.schools, lubna.classroom_memberships TO "
            + engine.dialect.identifier_preparer.quote(runtime)
        )
        connection.exec_driver_sql(
            f"SET LOCAL ROLE {engine.dialect.identifier_preparer.quote(runtime)}"
        )
        count = text("SELECT count(*) FROM lubna.teacher_events")
        assert connection.scalar(count) == 0
        connection.execute(
            text(
                "SELECT set_config('lubna.school_slug', :school, true), "
                "set_config('lubna.teacher_classroom', :room, true), "
                "set_config('lubna.teacher_membership', :member, true)"
            ),
            {"school": alpha.slug, "room": str(room), "member": str(membership_id)},
        )
        assert connection.scalar(count) == 1
        with pytest.raises(ProgrammingError), connection.begin_nested():
            connection.exec_driver_sql("DELETE FROM lubna.teacher_events")
        connection.execute(
            text("SELECT set_config('lubna.teacher_classroom', :room, true)"),
            {"room": str(other_room)},
        )
        assert connection.scalar(count) == 0


def test_bounds_assignments_and_idempotent_approval_audit(database):  # noqa: F811
    settings, engine, alpha, _, _ = database
    approval = sample_classroom(engine, alpha)
    base = path(alpha, f"teacher/classrooms/{alpha.classroom_ids[0]}")

    async def run():
        async with client_for(settings) as client:
            teacher = await teacher_for_classroom(client, alpha, alpha.classroom_ids[0])

            async def put(minimum, maximum):
                return await client.put(
                    f"{base}/bounds",
                    headers=teacher,
                    json={"minimum": minimum, "maximum": maximum},
                )

            problem(await put(3, 1), 422, "BOUNDS_NOT_ORDERED")
            assert (await put(1, 5)).status_code == 422
            decide_url = f"{base}/approvals/{approval}/decision"
            decision = {
                "decision": "approved",
                "decision_id": str(uuid4()),
                "note": "Ready",
            }
            problem(
                await client.post(decide_url, headers=teacher, json=decision),
                409,
                "BEYOND_BOUNDS",
            )
            assert (await put(1, 3)).status_code == 200
            assert (await put(1, 3)).status_code == 200
            for _ in range(2):
                assert (
                    await client.post(decide_url, headers=teacher, json=decision)
                ).status_code == 200
            problem(
                await client.post(
                    decide_url,
                    headers=teacher,
                    json={
                        **decision,
                        "decision": "rejected",
                        "decision_id": str(uuid4()),
                    },
                ),
                409,
                "ALREADY_DECIDED",
            )
            url = f"{base}/assignments"
            problem(
                await client.post(url, headers=teacher, json={"lesson_id": "unknown"}),
                422,
                "UNKNOWN_ACTIVITY",
            )
            payload = {"lesson_id": "ai-around-me", "due_date": "2027-01-03"}
            assert (
                await client.post(url, headers=teacher, json=payload)
            ).status_code == 201
            problem(
                await client.post(url, headers=teacher, json=payload),
                409,
                "ALREADY_ASSIGNED",
            )
            fresh = await client.get(f"{base}/dashboard", headers=teacher)
            assert fresh.status_code == 200
            controls = fresh.json()["controls"]
            assert controls["pending"] == []
            assert controls["bounds"] == {"minimum": 1, "maximum": 3}
            assert controls["assignments"][0]["lesson_id"] == "ai-around-me"
            assert [row["kind"] for row in controls["audit"]] == [
                "lesson-assigned",
                "approval-approved",
                "bounds-set",
                "approval-requested",
            ]
            assert controls["audit"][1]["details"]["note"] == "Ready"

    asyncio.run(run())
