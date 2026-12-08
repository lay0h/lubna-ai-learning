import asyncio
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401
from test_teacher_dashboard import teacher_for_classroom

from app.database.micro_challenges import MicroAssignment
from app.database.models import ClassroomMembership


def test_assessment_uses_teacher_bounds_and_reports_the_same_mastery(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    course = path(alpha, "learning")
    scope = path(alpha, f"teacher/classrooms/{alpha.classroom_ids[0]}")
    skill = "t13-word-context"

    async def exercise():
        async with client_for(settings) as client:
            student = authorization((await sign_in(client, alpha, "student"))["session_token"])
            teacher = await teacher_for_classroom(client, alpha, alpha.classroom_ids[0])
            stranger = authorization((await sign_in(client, beta, "student"))["session_token"])
            assert (await client.get(f"{course}/worlds", headers=student)).json()["microAvailable"]
            updated = await client.put(f"{scope}/bounds", headers=teacher, json={"minimum": 2, "maximum": 2})
            assert updated.status_code == 200, updated.text
            advice = (await client.get(f"{course}/adaptive/skills/{skill}", headers=student)).json()
            assert advice["recommendation"]["difficulty"] == 2
            offered = await client.post(f"{course}/micro/skills/{skill}/next", headers=student, json={})
            assert offered.status_code == 200, offered.text
            mission = offered.json()
            assert mission["challenge"]["difficulty"] == 2
            assert "answer" not in mission["challenge"] and "scoring" not in mission
            mission_id = UUID(mission["id"])
            with Session(engine) as owner:
                assignment = owner.get(MicroAssignment, mission_id)
                answers = assignment.scoring["answer"]
                student_id = assignment.membership_id
            url = f"{course}/micro/assignments/{mission_id}/attempts"
            submission = {"event": str(uuid4()), "answers": answers}
            problem(
                await client.post(path(beta, f"learning/micro/assignments/{mission_id}/attempts"),
                                  headers=stranger, json=submission),
                404, "CHALLENGE_NOT_FOUND",
            )
            attempt = await client.post(url, headers=student, json=submission)
            assert attempt.status_code == 200, attempt.text
            score = attempt.json()
            assert score["independent_observations"] == 1
            assert not score["recommendation"]["curriculum_unlock_granted"]
            assert (await client.post(url, headers=student, json=submission)).json() == score
            assert (await client.get(f"{scope}/dashboard", headers=student)).status_code == 403
            dashboard = (await client.get(f"{scope}/dashboard", headers=teacher)).json()
            pupil = next(row for row in dashboard["students"] if row["id"] == str(student_id))
            estimate = pupil["assessment_skills"][0]
            assert estimate["skill_id"] == skill and estimate["independent_observations"] == 1
            assert estimate["mastery_probability"] == score["mastery_probability"]
            assert pupil["completed"] == 0 and pupil["mastery_recorded"] == 0
            return student_id

    student_id = asyncio.run(exercise())
    with engine.begin() as db:
        teacher_id = db.scalar(select(ClassroomMembership.id).where(
            ClassroomMembership.classroom_id == alpha.classroom_ids[0],
            ClassroomMembership.role == "teacher",
        ))
        runtime = db.exec_driver_sql(
            "SELECT role.rolname FROM pg_policy AS policy "
            "JOIN pg_roles AS role ON role.oid = ANY(policy.polroles) "
            "WHERE policy.polrelid = 'lubna.lesson_progress'::regclass "
            "AND policy.polname = 'preview_only_delete_guard'"
        ).scalar_one()
        quoted = engine.dialect.identifier_preparer.quote(runtime)
        db.exec_driver_sql(f"GRANT USAGE ON SCHEMA lubna TO {quoted}")
        db.exec_driver_sql(f"GRANT SELECT ON lubna.schools, lubna.classroom_memberships TO {quoted}")
        db.exec_driver_sql(f"SET LOCAL ROLE {quoted}")
        count = text("SELECT count(*) FROM lubna.micro_events")
        assert db.scalar(count) == 0
        db.execute(text("SELECT set_config('lubna.school_slug', :school, true)"), {"school": alpha.slug})
        db.execute(
            text("SELECT set_config('lubna.adaptive_membership', :member, true)"),
            {"member": str(student_id)},
        )
        assert db.scalar(count) == 1
        with pytest.raises(ProgrammingError), db.begin_nested():
            db.exec_driver_sql("UPDATE lubna.micro_events SET outcome = '{}'::jsonb")
        db.exec_driver_sql("SELECT set_config('lubna.adaptive_membership', '', true)")
        db.execute(text(
            "SELECT set_config('lubna.teacher_membership', :teacher, true), "
            "set_config('lubna.teacher_classroom', :room, true)"
        ), {"teacher": str(teacher_id), "room": str(alpha.classroom_ids[0])})
        assert db.scalar(count) == 1
        db.execute(text("SELECT set_config('lubna.teacher_classroom', :room, true)"),
                   {"room": str(alpha.classroom_ids[1])})
        assert db.scalar(count) == 0
