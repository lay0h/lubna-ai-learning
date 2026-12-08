
import asyncio

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.engine import URL

from app.config import Settings
from app.main import create_app

ORIGIN = "https://labna-demo.onrender.com"
SCHOOL = "synthetic-render"


def demo_settings(tmp_path, **overrides):
    ca = tmp_path / "ca.crt"
    ca.touch()
    values = {
        "hosted_demo_school_slug": SCHOOL,
        "hosted_demo_origin": ORIGIN,
        "migration_database_url": None,
        "database_url": URL.create(
            "postgresql+psycopg", username="demo_runtime", host="db.fixture.supabase.co",
            database="postgres", query={"sslmode": "verify-full", "sslrootcert": str(ca)},
        ).render_as_string(),
    }
    return Settings(_env_file=None, **(values | overrides))


@pytest.mark.parametrize("flag", [
    "full_journey_preview", "team_testing", "cv_internal_preview_enabled",
    "t04_tutor_preview", "allow_loopback_http_cookie",
])
def test_hosted_demo_refuses_research_and_loopback_options(tmp_path, flag):
    with pytest.raises(RuntimeError, match="Hosted demos require classroom mode"):
        create_app(demo_settings(tmp_path, **{flag: True}))


def test_hosted_demo_requires_synthetic_school_and_verified_database(tmp_path):
    with pytest.raises(ValidationError, match="dedicated synthetic"):
        demo_settings(tmp_path, hosted_demo_school_slug="another-school")
    with pytest.raises(RuntimeError, match="verify-full"):
        create_app(demo_settings(tmp_path, database_url="postgresql://demo@db.fixture.supabase.co/postgres"))


def test_hosted_demo_accepts_its_host_and_denies_other_schools(tmp_path):
    settings = demo_settings(tmp_path)
    app = create_app(settings)
    app.state.settings = settings

    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN.replace("https:", "http:"),
        ) as client:
            health = await client.get("/healthz", headers={"Host": "127.0.0.1"})
            assert health.status_code == 200
            assert health.headers["Permissions-Policy"] == "camera=(), microphone=()"
            denied_host = await client.get(f"/v1/schools/{SCHOOL}/auth/session", headers={
                "Host": "foreign.test", "X-Forwarded-Host": "labna-demo.onrender.com",
            })
            assert denied_host.status_code == 404
            denied_school = await client.get("/v1/schools/synthetic-other/auth/session")
            assert denied_school.status_code == 404
            assert denied_school.json()["code"] == "DEMO_UNAVAILABLE"
            # The approved school reaches the ordinary session dependency.
            # The database lifespan is intentionally inactive in this test.
            allowed_school = await client.get(f"/v1/schools/{SCHOOL}/auth/session")
            assert allowed_school.status_code == 503
            assert allowed_school.headers["Cache-Control"] == "no-store"

    asyncio.run(scenario())
