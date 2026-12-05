import asyncio
import hashlib
import os
import secrets
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from sqlalchemy import inspect, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.connection import create_database_engine
from app.database.models import (
    AuthSession,
    Classroom,
    ClassroomMembership,
    EnrollmentCode,
    School,
)
from app.main import create_app
from app.services.seed import create_demo_school


@pytest.fixture
def database(monkeypatch):
    raw_url = os.environ.get("LUBNA_TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip(
            "Set LUBNA_TEST_DATABASE_URL to a disposable loopback PostgreSQL database."
        )
    url = make_url(raw_url)
    assert url.drivername in {"postgresql", "postgresql+psycopg"}
    assert url.host in {"127.0.0.1", "::1"} and not url.query
    assert (url.database or "").startswith("lubna_test_")
    settings = Settings(
        database_url=raw_url, t01_secret_key=secrets.token_urlsafe(32), _env_file=None
    )
    monkeypatch.setenv("LUBNA_MIGRATION_DATABASE_URL", raw_url)
    config = Config("alembic.ini")
    engine = create_database_engine(settings)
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
            with Session(engine) as db, db.begin():
                alpha = create_demo_school(db, settings.access_key(), "synthetic-alpha")
                beta = create_demo_school(db, settings.access_key(), "synthetic-beta")
                school_id = db.scalar(
                    select(School.id).where(School.slug == alpha.slug)
                )
                unassigned = Classroom(
                    school_id=school_id, display_name="Synthetic unassigned classroom"
                )
                db.add(unassigned)
                db.flush()
                unassigned_id = unassigned.id
            yield settings, engine, alpha, beta, unassigned_id
        finally:
            command.downgrade(config, "base")
    finally:
        engine.dispose()


@asynccontextmanager
async def client_for(settings, base_url="http://test"):
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        AsyncClient(transport=ASGITransport(app=app), base_url=base_url) as client,
    ):
        yield client


def path(school, suffix):
    return f"/v1/schools/{school.slug}/{suffix}"


def authorization(token):
    return {"Authorization": f"Bearer {token}"}


def problem(response, status, code):
    assert response.status_code == status, response.text
    assert response.headers["content-type"].startswith("application/problem+json")
    assert response.json()["code"] == code


async def sign_in(client, school, role):
    password = school.teacher_password if role == "teacher" else school.student_password
    response = await client.post(
        path(school, "auth/session"),
        json={
            "role": role,
            "username": role.upper(),
            "password": password,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def test_registration_shared_codes_and_errors(database):
    settings, engine, alpha, beta, _ = database

    async def scenario():
        async with client_for(settings) as client:

            async def register(
                username, code, school=alpha, password="synthetic passphrase example"
            ):
                return await client.post(
                    path(school, "auth/student/register"),
                    json={
                        "username": username,
                        "password": password,
                        "classroom_code": code,
                    },
                )

            wrong = await register("candidate", "BAD-CLASSROOM")
            problem(wrong, 422, "INVALID_CLASSROOM_CODE")
            assert wrong.json()["errors"] == [
                {"field": "classroom_code", "code": "INVALID_CLASSROOM_CODE"}
            ]
            problem(
                await register("candidate", alpha.classroom_code, school=beta),
                422,
                "INVALID_CLASSROOM_CODE",
            )
            problem(
                await register("candidate", alpha.classroom_code, password="weak"),
                422,
                "WEAK_PASSWORD",
            )
            first, second = await asyncio.gather(
                register("new-learner", alpha.classroom_code.lower()),
                register("another-learner", alpha.classroom_code),
            )
            assert {first.status_code, second.status_code} == {201}, (
                first.text,
                second.text,
            )
            assert first.json()["membership_id"] != second.json()["membership_id"]
            assert first.json()["classroom"]["id"] == second.json()["classroom"]["id"]
            problem(
                await register("NEW-LEARNER", alpha.classroom_code),
                409,
                "DUPLICATE_USERNAME",
            )

            with Session(engine) as db, db.begin():
                code = db.scalar(
                    select(EnrollmentCode).where(
                        EnrollmentCode.classroom_id == alpha.classroom_ids[0]
                    )
                )
                code.revoked_at = datetime.now(UTC)
                expired = db.scalar(
                    select(EnrollmentCode).where(
                        EnrollmentCode.classroom_id == beta.classroom_ids[0]
                    )
                )
                expired.created_at = datetime.now(UTC) - timedelta(hours=2)
                expired.expires_at = datetime.now(UTC) - timedelta(hours=1)
            problem(
                await register("after-revocation", alpha.classroom_code),
                422,
                "INVALID_CLASSROOM_CODE",
            )
            problem(
                await register("after-expiry", beta.classroom_code, school=beta),
                422,
                "INVALID_CLASSROOM_CODE",
            )
            assert (
                await client.get(
                    path(alpha, "auth/session"),
                    headers=authorization(first.json()["session_token"]),
                )
            ).status_code == 200

    asyncio.run(scenario())


def test_browser_sessions_are_httponly_and_check_origin(database):
    settings, _, alpha, _, _ = database

    async def scenario():
        async with client_for(settings, "https://test") as client:
            endpoint = path(alpha, "auth/session")
            data = {
                "role": "student",
                "username": "student",
                "password": alpha.student_password,
            }
            browser = {"X-Lubna-Session": "cookie", "Origin": "https://test"}
            problem(
                await client.post(
                    endpoint, json=data, headers={"Origin": "https://elsewhere"}
                ),
                403,
                "ACCESS_DENIED",
            )
            problem(
                await client.post(
                    endpoint,
                    json=data,
                    headers={**browser, "Origin": "https://elsewhere"},
                ),
                403,
                "ACCESS_DENIED",
            )
            result = await client.post(endpoint, json=data, headers=browser)
            assert result.status_code == 200
            assert "session_token" not in result.json()
            cookie = result.headers["set-cookie"]
            assert (
                "HttpOnly" in cookie
                and "Secure" in cookie
                and "SameSite=strict" in cookie
            )
            assert (
                await client.get(endpoint, headers={"X-Lubna-Session": "cookie"})
            ).status_code == 200
            problem(
                await client.delete(
                    endpoint, headers={**browser, "Origin": "https://elsewhere"}
                ),
                403,
                "ACCESS_DENIED",
            )
            assert (await client.get(endpoint)).status_code == 200
            assert (await client.delete(endpoint, headers=browser)).status_code == 204
            problem(await client.get(endpoint), 401, "INVALID_SESSION")

    asyncio.run(scenario())


def test_session_expiry_revocation_and_membership_end(database):
    settings, engine, alpha, beta, _ = database

    async def scenario():
        async with client_for(settings) as client:
            invalid = await client.post(
                path(alpha, "auth/session"),
                json={
                    "role": "student",
                    "username": "student",
                    "password": "synthetic bad secret",
                },
            )
            problem(invalid, 401, "INVALID_CREDENTIALS")
            assert "synthetic bad secret" not in invalid.text
            for role, user, password in [
                ("teacher", "student", alpha.student_password),
                ("student", "teacher", alpha.teacher_password),
            ]:
                problem(
                    await client.post(
                        path(alpha, "auth/session"),
                        json={
                            "role": role,
                            "username": user,
                            "password": password,
                        },
                    ),
                    401,
                    "INVALID_CREDENTIALS",
                )

            issued = await sign_in(client, alpha, "student")
            token = issued["session_token"]
            auth = authorization(token)
            current = path(alpha, "auth/session")
            valid = await client.get(current, headers=auth)
            assert valid.status_code == 200
            assert valid.headers["cache-control"] == "no-store"
            assert "session_token" not in valid.json()
            problem(
                await client.get(path(beta, "auth/session"), headers=auth),
                401,
                "INVALID_SESSION",
            )
            assert (
                await client.delete(path(beta, "auth/session"), headers=auth)
            ).status_code == 204
            assert (await client.get(current, headers=auth)).status_code == 200
            with Session(engine) as db, db.begin():
                session = db.scalar(
                    select(AuthSession).where(
                        AuthSession.token_digest
                        == hashlib.sha256(token.encode()).digest()
                    )
                )
                assert session is not None
                session.issued_at = datetime.now(UTC) - timedelta(minutes=5)
                session.expires_at = datetime.now(UTC) - timedelta(minutes=1)
            problem(await client.get(current, headers=auth), 401, "SESSION_EXPIRED")
            fresh = await sign_in(client, alpha, "student")
            new_auth = authorization(fresh["session_token"])
            assert (await client.delete(current, headers=new_auth)).status_code == 204
            assert (await client.delete(current, headers=new_auth)).status_code == 204
            problem(await client.get(current, headers=new_auth), 401, "INVALID_SESSION")
            fresh = await sign_in(client, alpha, "student")
            with Session(engine) as db, db.begin():
                membership = db.scalar(
                    select(ClassroomMembership).where(
                        ClassroomMembership.school_id
                        == select(School.id)
                        .where(School.slug == alpha.slug)
                        .scalar_subquery(),
                        ClassroomMembership.role == "student",
                    )
                )
                membership.ended_at = datetime.now(UTC)
            problem(
                await client.get(
                    current, headers=authorization(fresh["session_token"])
                ),
                401,
                "INVALID_SESSION",
            )

    asyncio.run(scenario())


def test_teacher_classroom_switch_and_role_isolation(database):
    settings, _, alpha, beta, unassigned = database

    async def scenario():
        async with client_for(settings) as client:
            teacher = await sign_in(client, alpha, "teacher")
            teacher_headers = authorization(teacher["session_token"])
            student = await sign_in(client, alpha, "student")
            student_headers = authorization(student["session_token"])

            rooms = await client.get(
                path(alpha, "me/classrooms"), headers=teacher_headers
            )
            assert rooms.status_code == 200
            assert {item["id"] for item in rooms.json()["items"]} == set(
                map(str, alpha.classroom_ids)
            )
            problem(
                await client.get(path(alpha, "me/classrooms"), headers=student_headers),
                403,
                "ACCESS_DENIED",
            )
            problem(
                await client.get(
                    path(alpha, "me/student-profile"), headers=teacher_headers
                ),
                403,
                "ACCESS_DENIED",
            )
            switch = path(alpha, "auth/session/classroom")
            for room in [unassigned, beta.classroom_ids[0]]:
                problem(
                    await client.post(
                        switch,
                        headers=teacher_headers,
                        json={"classroom_id": str(room)},
                    ),
                    404,
                    "CLASSROOM_NOT_FOUND",
                )
            target = next(
                room
                for room in map(str, alpha.classroom_ids)
                if room != teacher["classroom"]["id"]
            )
            problem(
                await client.post(
                    switch, headers=student_headers, json={"classroom_id": target}
                ),
                403,
                "ACCESS_DENIED",
            )
            result = await client.post(
                switch, headers=teacher_headers, json={"classroom_id": target}
            )
            assert result.status_code == 200, result.text
            assert result.json()["classroom"]["id"] == target
            assert result.json()["expires_at"] == teacher["expires_at"]
            problem(
                await client.get(path(alpha, "auth/session"), headers=teacher_headers),
                401,
                "INVALID_SESSION",
            )
            new_headers = authorization(result.json()["session_token"])
            assert (
                await client.get(path(alpha, "auth/session"), headers=new_headers)
            ).json()["classroom"]["id"] == target

    asyncio.run(scenario())


def test_profile_persistence_and_concurrent_edit_protection(database):
    settings, _, alpha, _, _ = database

    async def scenario():
        async with client_for(settings) as client:
            student = await sign_in(client, alpha, "student")
            auth = authorization(student["session_token"])
            profile = path(alpha, "me/student-profile")
            original = await client.get(profile, headers=auth)
            assert original.json()["avatar"]["body"] == "#ffffff"
            assert original.json()["onboarding_completed_at"] is None
            avatar = {
                "body": "#c4b2ed",
                "light": "#ffffff",
                "eye": "#c7cdd6",
                "visor": "#233951",
                "fly": True,
                "accessories": ["star"],
            }
            onboarding = {
                "avatar": avatar,
                "interests": ["robotics"],
                "preferred_activity": "hands_on",
            }
            problem(
                await client.put(
                    profile + "/onboarding", headers=auth, json=onboarding
                ),
                428,
                "PROFILE_VERSION_REQUIRED",
            )
            completed = await client.put(
                profile + "/onboarding",
                headers={**auth, "If-Match": original.headers["etag"]},
                json=onboarding,
            )
            assert completed.status_code == 200, completed.text
            assert completed.json()["onboarding_completed_at"] is not None
            problem(
                await client.put(
                    profile + "/avatar",
                    headers={**auth, "If-Match": original.headers["etag"]},
                    json=avatar,
                ),
                412,
                "PROFILE_VERSION_MISMATCH",
            )
            avatar["accessories"] = ["crown", "flower", "moon"]
            problem(
                await client.put(
                    profile + "/avatar",
                    headers={**auth, "If-Match": completed.headers["etag"]},
                    json={**avatar, "accessories": [*avatar["accessories"], "heart"]},
                ),
                422,
                "ACCESSORY_LIMIT",
            )
            legacy_payload = {
                key: value for key, value in avatar.items() if key != "visor"
            }
            saved = await client.put(
                profile + "/avatar",
                headers={**auth, "If-Match": completed.headers["etag"]},
                json=legacy_payload,
            )
            assert saved.status_code == 200, saved.text
            await client.delete(path(alpha, "auth/session"), headers=auth)
            returning = await sign_in(client, alpha, "student")
            restored = await client.get(
                profile, headers=authorization(returning["session_token"])
            )
            assert restored.json() == saved.json()
            assert restored.json()["avatar"] == avatar
            assert restored.json()["interests"] == ["robotics"]
            assert restored.json()["preferred_activity"] == "hands_on"
            # Leave the synthetic profile compatible with the fixture's downgrade.
            legacy_compatible = await client.put(
                profile + "/avatar",
                headers={
                    **authorization(returning["session_token"]),
                    "If-Match": restored.headers["etag"],
                },
                json={**avatar, "accessories": ["crown"]},
            )
            assert legacy_compatible.status_code == 200

    asyncio.run(scenario())


def test_rate_limiting_validation_redaction_and_swagger(database, monkeypatch):
    settings, _, alpha, _, _ = database
    settings = settings.model_copy(update={"auth_identity_limit": 2})
    fixed_time = datetime.now(UTC).replace(second=20, microsecond=0)

    class FixedClock(datetime):
        @classmethod
        def now(cls, tz=None):
            return fixed_time.astimezone(tz)

    monkeypatch.setattr("app.api.access.datetime", FixedClock)

    async def scenario():
        async with client_for(settings) as client:
            endpoint = path(alpha, "auth/session")
            data = {
                "role": "student",
                "username": "student",
                "password": "synthetic wrong password",
            }
            invalid = await client.post(
                endpoint, json={**data, "password": "SECRET" * 25}
            )
            problem(invalid, 422, "VALIDATION_ERROR")
            assert "SECRET" not in invalid.text
            assert invalid.json()["errors"] == [
                {"field": "password", "code": "WEAK_PASSWORD"}
            ]
            for _ in range(2):
                problem(
                    await client.post(endpoint, json=data), 401, "INVALID_CREDENTIALS"
                )
            limited = await client.post(
                endpoint, json={**data, "username": " STUDENT "}
            )
            problem(limited, 429, "RATE_LIMITED")
            assert 1 <= int(limited.headers["retry-after"]) <= 60
            assert (await client.get("/docs")).status_code == 200
            schema = (await client.get("/openapi.json")).json()
            assert "/v1/schools/{school_slug}/auth/student/register" in schema["paths"]
            assert (
                schema["components"]["securitySchemes"]["HTTPBearer"]["scheme"]
                == "bearer"
            )

    asyncio.run(scenario())
