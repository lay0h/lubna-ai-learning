import asyncio
import secrets
from io import StringIO
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from sqlalchemy.engine import URL

from app.config import Settings
from app.main import create_app
from app.services.passwords import hash_password, verify_password

BACKEND = Path(__file__).resolve().parents[1]


def test_health_is_available_without_a_database():
    async def request_health():
        transport = ASGITransport(app=create_app())
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            return await client.get("/healthz")

    response = asyncio.run(request_health())
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_use_explicit_secret_urls(monkeypatch):
    password = f"{secrets.token_urlsafe(16)}@synthetic"
    synthetic_url = URL.create(
        "postgresql",
        username="app",
        password=password,
        host="127.0.0.1",
        database="lubna_test",
    )
    monkeypatch.setenv(
        "LUBNA_DATABASE_URL", synthetic_url.render_as_string(hide_password=False)
    )
    monkeypatch.delenv("LUBNA_MIGRATION_DATABASE_URL", raising=False)
    settings = Settings(_env_file=None)

    assert settings.runtime_url().drivername == "postgresql+psycopg"
    assert settings.runtime_url().password == password
    assert password not in repr(settings)
    with pytest.raises(RuntimeError, match="LUBNA_MIGRATION_DATABASE_URL"):
        settings.migration_url()

    monkeypatch.setenv("LUBNA_DATABASE_URL", "sqlite:///unsupported")
    with pytest.raises(ValidationError, match="Expected a PostgreSQL connection URL"):
        Settings(_env_file=None)


def test_argon2id_password_hashes_are_salted_and_verified():
    password = "synthetic password for verification"
    first = hash_password(password)
    second = hash_password(password)
    assert first.startswith("$argon2id$")
    assert first != second
    assert verify_password(password, first)
    assert not verify_password("incorrect", first)
    assert not verify_password(password, "$argon2id$invalid")
    assert not verify_password(password, password)


def test_initial_migration_renders_offline_without_database_settings(monkeypatch):
    monkeypatch.delenv("LUBNA_MIGRATION_DATABASE_URL", raising=False)
    buffer = StringIO()
    config = Config(str(BACKEND / "alembic.ini"), output_buffer=buffer)
    command.upgrade(config, "0001_t01", sql=True)
    sql = buffer.getvalue()

    assert "CREATE SCHEMA lubna" in sql
    assert "REVOKE ALL ON SCHEMA lubna FROM PUBLIC" in sql
    assert "CREATE TABLE lubna.classroom_enrollment_codes" in sql
    assert "CREATE UNIQUE INDEX uq_classroom_memberships_one_active_student" in sql
    assert "WHERE role = 'student' AND ended_at IS NULL" in sql
    assert "INSERT INTO lubna." not in sql
