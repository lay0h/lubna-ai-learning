import asyncio
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.engine import URL

from app.api.learning import block_reason
from app.config import Settings
from app.main import create_app


def preview_settings(*, host="127.0.0.1", database="lubna_preview_test"):
    url = URL.create("postgresql", username="preview", host=host, database=database)
    return Settings(
        _env_file=None,
        database_url=url.render_as_string(hide_password=False),
        t01_secret_key="x" * 40,
        full_journey_preview=True,
    )


def test_full_preview_requires_its_own_loopback_database():
    with pytest.raises(RuntimeError, match="sslmode=verify-full"):
        create_app(preview_settings(host="db.example.test"))
    with pytest.raises(RuntimeError, match="lubna_preview"):
        create_app(preview_settings(database="lubna_dev_shared"))
    with pytest.raises(RuntimeError, match="requires a PostgreSQL connection"):
        create_app(Settings(_env_file=None, database_url=None, full_journey_preview=True))


def test_t14_research_requires_loopback_preview_and_matches_one_principal(monkeypatch):
    import app.api.learning as learning

    researcher = uuid4()
    settings = preview_settings()
    settings.t14_adult_research_student_id = researcher
    create_app(settings)
    with pytest.raises(RuntimeError, match="T14 adult research requires the local"):
        create_app(settings.model_copy(update={"full_journey_preview": False}))

    account = SimpleNamespace(id=researcher)
    monkeypatch.setattr(learning, "principal", lambda *_: SimpleNamespace(account=account))
    monkeypatch.setattr(learning, "scoped_rows", lambda *_: {})
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(settings=settings)))
    db = SimpleNamespace(begin=nullcontext, info={"settings": settings}, scalar=lambda _: False)
    assert learning.worlds("synthetic-preview", None, db, request)["engagementResearch"] is True
    account.id = uuid4()
    assert "engagementResearch" not in learning.worlds("synthetic-preview", None, db, request)
    account.id = researcher
    settings.full_journey_preview = False
    settings.discovery_student_flow = False
    assert "engagementResearch" not in learning.worlds("synthetic-preview", None, db, request)


def test_full_preview_enables_only_currently_registered_student_world_routes():
    settings = preview_settings()
    app = create_app(settings)
    assert settings.discovery_student_flow
    assert settings.vision_student_flow
    assert settings.language_student_flow
    assert settings.detective_v2_student_flow
    assert settings.prompt_lab_v2_student_flow
    assert not settings.local_demo_passwords
    paths = app.openapi()["paths"]
    assert any(path.endswith("/learning/preview/reset") for path in paths)
    assert any("/detective" in path for path in paths)
    assert any("/prompt-lab" in path for path in paths)


def test_full_preview_bypasses_teacher_locks_but_default_does_not():
    node = {"approval": "major-transition", "requires": ["prior"]}
    assert block_reason(node, {}) == "PREREQUISITES_REQUIRED"
    assert block_reason(node, {}, full_preview=True) is None


def test_full_preview_api_rejects_non_loopback_clients():
    app = create_app(preview_settings())

    async def scenario():
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app, client=("203.0.113.12", 4567)),
                base_url="http://preview.test",
            ) as client,
        ):
            response = await client.get("/healthz")
            assert response.status_code == 404
            assert response.json()["code"] == "PREVIEW_UNAVAILABLE"

    asyncio.run(scenario())


def test_full_preview_api_rejects_other_school_slugs():
    app = create_app(preview_settings())

    async def scenario():
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app, client=("127.0.0.1", 4567)),
                base_url="http://127.0.0.1:8000",
            ) as client,
        ):
            response = await client.get("/v1/schools/real-school/auth/session")
            assert response.status_code == 404
            assert response.json()["code"] == "PREVIEW_UNAVAILABLE"

    asyncio.run(scenario())


def test_normal_app_cannot_route_to_reserved_preview_school():
    app = create_app(Settings(_env_file=None, database_url=None))

    async def scenario():
        async with (
            app.router.lifespan_context(app),
            AsyncClient(
                transport=ASGITransport(app=app, client=("127.0.0.1", 4567)),
                base_url="http://127.0.0.1:8000",
            ) as client,
        ):
            response = await client.post(
                "/v1/schools/synthetic-preview/auth/session",
                json={"role": "student", "username": "preview", "password": "invalid"},
            )
            assert response.status_code == 404
            assert response.json()["code"] == "PREVIEW_UNAVAILABLE"

    asyncio.run(scenario())


def test_supabase_preview_requires_verify_full_ca_and_separate_roles(tmp_path: Path):
    ca_file = tmp_path / "supabase-ca.crt"
    ca_file.write_text("test certificate placeholder", encoding="ascii")
    runtime_url = URL.create(
        "postgresql+psycopg",
        username="runtime",
        password="runtime-secret",
        host="region.pooler.supabase.com",
        port=6543,
        database="postgres",
        query={"sslmode": "verify-full", "sslrootcert": str(ca_file)},
    )
    migration_url = URL.create(
        "postgresql+psycopg",
        username="migration",
        password="migration-secret",
        host="region.pooler.supabase.com",
        port=6543,
        database="postgres",
        query={"sslmode": "verify-full", "sslrootcert": str(ca_file)},
    )
    settings = Settings(
        _env_file=None,
        database_url=runtime_url.render_as_string(hide_password=False),
        migration_database_url=migration_url.render_as_string(hide_password=False),
        t01_secret_key="x" * 40,
        full_journey_preview=True,
    )
    app = create_app(settings)
    assert settings.discovery_student_flow
    assert not settings.discovery_preview
    assert any(path.endswith("/learning/preview/reset") for path in app.openapi()["paths"])


def test_supabase_preview_rejects_missing_or_unverified_migration_connection(tmp_path: Path):
    ca_file = tmp_path / "supabase-ca.crt"
    ca_file.write_text("test certificate placeholder", encoding="ascii")
    runtime_url = URL.create(
        "postgresql+psycopg",
        username="runtime",
        password="runtime-secret",
        host="region.pooler.supabase.com",
        port=6543,
        database="postgres",
        query={"sslmode": "verify-full", "sslrootcert": str(ca_file)},
    )
    settings = Settings(
        _env_file=None,
        database_url=runtime_url.render_as_string(hide_password=False),
        migration_database_url=runtime_url.render_as_string(hide_password=False),
        t01_secret_key="x" * 40,
        full_journey_preview=True,
    )
    with pytest.raises(RuntimeError, match="separate roles"):
        create_app(settings)


def test_supabase_preview_accepts_libpq_system_roots_with_verify_full():
    runtime_url = URL.create(
        "postgresql+psycopg",
        username="runtime",
        password="runtime-secret",
        host="region.pooler.supabase.com",
        port=6543,
        database="postgres",
        query={"sslmode": "verify-full", "sslrootcert": "system"},
    )
    migration_url = URL.create(
        "postgresql+psycopg",
        username="migration",
        password="migration-secret",
        host="region.pooler.supabase.com",
        port=6543,
        database="postgres",
        query={"sslmode": "verify-full", "sslrootcert": "system"},
    )
    app = create_app(
        Settings(
            _env_file=None,
            database_url=runtime_url.render_as_string(hide_password=False),
            migration_database_url=migration_url.render_as_string(hide_password=False),
            t01_secret_key="x" * 40,
            full_journey_preview=True,
        )
    )
    assert app


def test_preview_reset_route_is_not_registered_by_default():
    app = create_app(Settings(_env_file=None))
    assert not any(
        path.endswith("/learning/preview/reset") for path in app.openapi()["paths"]
    )
