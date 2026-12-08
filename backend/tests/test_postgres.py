import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (
    Account,
    AuthSession,
    Classroom,
    ClassroomMembership,
    EnrollmentCode,
    School,
    StudentAvatarAccessory,
    StudentInterest,
    StudentProfile,
)
from app.services.passwords import hash_password


def add(session, record):
    session.add(record)
    session.flush()
    return record


def reject(session, record, sqlstate):
    with pytest.raises(IntegrityError) as error, session.begin_nested():
        add(session, record)
    assert error.value.orig.sqlstate == sqlstate


def exercise_constraints(engine):
    now = datetime.now(UTC)
    expiry = now + timedelta(hours=1)
    password_hash = hash_password("synthetic fixture passphrase")

    with Session(engine, expire_on_commit=False) as session:
        school = add(
            session, School(slug="synthetic-a", display_name="Synthetic School A")
        )
        other_school = add(
            session, School(slug="synthetic-b", display_name="Synthetic School B")
        )

        def classroom(owner, name):
            return add(session, Classroom(school_id=owner.id, display_name=name))

        first = classroom(school, "Synthetic A1")
        second = classroom(school, "Synthetic A2")
        other_class = classroom(other_school, "Synthetic B1")

        def account(username, role="student"):
            return add(
                session,
                Account(
                    school_id=school.id,
                    role=role,
                    username=username,
                    username_key=username,
                    display_name=username,
                    password_hash=password_hash,
                ),
            )

        student = account("learner-one")
        other_student = account("learner-two")
        teacher = account("teacher-one", "teacher")
        code = add(
            session,
            EnrollmentCode(
                school_id=school.id,
                classroom_id=first.id,
                code_digest=sha256(b"synthetic enrollment fixture").digest(),
                created_at=now,
                expires_at=expiry,
            ),
        )

        def membership(who, room, *, enrollment=None, role=None):
            return ClassroomMembership(
                school_id=who.school_id,
                account_id=who.id,
                classroom_id=room.id,
                role=role or who.role,
                enrollment_code_id=enrollment,
                joined_at=now,
            )

        student_membership = add(
            session, membership(student, first, enrollment=code.id)
        )
        add(session, membership(other_student, first, enrollment=code.id))
        add(session, membership(teacher, first))
        add(session, membership(teacher, second))
        reject(session, membership(teacher, second), "23505")
        reject(session, membership(student, second), "23505")
        reject(session, membership(teacher, other_class), "23503")
        reject(session, membership(student, second, role="teacher"), "23503")
        reject(session, membership(teacher, first, enrollment=code.id), "23514")

        code.revoked_at = now
        student_membership.ended_at = now
        session.flush()
        reject(session, membership(student, second, enrollment=code.id), "23503")
        new_membership = add(session, membership(student, second))
        add(
            session,
            AuthSession(
                school_id=school.id,
                membership_id=new_membership.id,
                token_digest=sha256(b"synthetic session fixture").digest(),
                issued_at=now,
                expires_at=expiry,
            ),
        )
        reject(
            session,
            AuthSession(
                school_id=other_school.id,
                membership_id=new_membership.id,
                token_digest=sha256(b"synthetic invalid scope").digest(),
                issued_at=now,
                expires_at=expiry,
            ),
            "23503",
        )
        reject(
            session,
            AuthSession(
                school_id=school.id,
                membership_id=new_membership.id,
                token_digest=sha256(b"synthetic invalid expiry").digest(),
                issued_at=now,
                expires_at=now,
            ),
            "23514",
        )

        profile_key = (school.id, student.id)
        profile = add(
            session, StudentProfile(school_id=school.id, student_id=student.id)
        )
        assert (profile.body_color, profile.light_color, profile.eye_color) == (
            "#ffffff",
            "#ffffff",
            "#c7cdd6",
        )
        assert profile.onboarding_completed_at is None
        reject(
            session, StudentProfile(school_id=school.id, student_id=teacher.id), "23503"
        )
        profile.body_color = "#c4b2ed"
        profile.preferred_activity_key = "hands_on"
        profile.onboarding_completed_at = now
        add(
            session,
            StudentAvatarAccessory(
                school_id=school.id,
                student_id=student.id,
                accessory_key="star",
            ),
        )
        add(
            session,
            StudentInterest(
                school_id=school.id,
                student_id=student.id,
                interest_key="robotics",
            ),
        )
        session.commit()

    with Session(engine) as session:
        restored = session.get(StudentProfile, profile_key)
        assert restored.body_color == "#c4b2ed"
        assert restored.preferred_activity_key == "hands_on"
        assert restored.onboarding_completed_at == now
        assert session.get(StudentAvatarAccessory, (*profile_key, "star")) is not None
        assert session.get(StudentInterest, (*profile_key, "robotics")) is not None


def test_initial_migration_and_postgres_constraints(monkeypatch):
    raw_url = os.environ.get("LUBNA_TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip(
            "Set LUBNA_TEST_DATABASE_URL to an empty, disposable PostgreSQL database."
        )
    url = make_url(raw_url)
    if (
        url.drivername not in {"postgresql", "postgresql+psycopg"}
        or url.host not in {"127.0.0.1", "::1"}
        or url.query
        or not (url.database or "").startswith("lubna_test_")
    ):
        pytest.fail(
            "Use a loopback PostgreSQL database named lubna_test_… with no URL options."
        )

    engine = create_engine(
        url.set(drivername="postgresql+psycopg"), hide_parameters=True
    )
    monkeypatch.setenv("LUBNA_MIGRATION_DATABASE_URL", raw_url)
    config = Config("alembic.ini")
    try:
        inspector = inspect(engine)
        assert set(inspector.get_schema_names()) <= {"public", "information_schema"}
        tables = set(inspector.get_table_names(schema="public"))
        assert tables <= {"lubna_alembic_version"}
        if tables:
            with engine.connect() as connection:
                assert not connection.exec_driver_sql(
                    "SELECT EXISTS (SELECT 1 FROM public.lubna_alembic_version)"
                ).scalar_one()

        command.upgrade(config, "head")
        try:
            command.check(config)
            exercise_constraints(engine)
        finally:
            command.downgrade(config, "base")
        assert not inspect(engine).has_schema("lubna")
    finally:
        engine.dispose()
