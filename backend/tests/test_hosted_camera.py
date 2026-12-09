import asyncio
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from test_hosted_demo import ORIGIN, SCHOOL
from test_hosted_team import AUTH, team_settings

from app.api import engagement
from app.api.access import database_session
from app.config import TEAM_TESTING_RESEARCH_USERNAME
from app.main import create_app
from app.services.access_errors import AccessError

ASSETS = f"/v1/schools/{SCHOOL}/learning/t14-research"


def camera_settings(tmp_path, **overrides):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<!doctype html><title>LABNA fixture</title>")
    runtime = tmp_path / "runtime"
    for resource in engagement.RUNTIME_TYPES:
        fixture = runtime / resource
        fixture.parent.mkdir(parents=True, exist_ok=True)
        fixture.write_text("synthetic camera artifact")
    fields = {
        "flutter_web_dir": web,
        "t14_hosted_camera": True,
        "t14_hosted_adult_research_student_id": uuid4(),
        "t14_hosted_runtime_dir": runtime,
    }
    return team_settings(tmp_path, **(fields | overrides))


def test_hosted_camera_requires_adult_and_complete_private_runtime(tmp_path):
    settings = camera_settings(tmp_path)
    with pytest.raises(RuntimeError, match="adult research account"):
        create_app(settings.model_copy(update={"t14_hosted_adult_research_student_id": None}))
    with pytest.raises(RuntimeError, match="private camera runtime"):
        create_app(settings.model_copy(update={"t14_hosted_runtime_dir": settings.flutter_web_dir}))
    with pytest.raises(RuntimeError, match="adult research account"):
        create_app(settings.model_copy(update={"hosted_team_testing": False}))
    with pytest.raises(RuntimeError, match="only for the enabled"):
        create_app(settings.model_copy(update={"t14_hosted_camera": False}))
    (settings.t14_hosted_runtime_dir / "face_landmarker.task").unlink()
    with pytest.raises(RuntimeError, match="complete reviewed MediaPipe runtime"):
        create_app(settings)


def test_hosted_camera_scope_and_resources_remain_private(tmp_path, monkeypatch):
    settings = camera_settings(tmp_path)
    adult = settings.t14_hosted_adult_research_student_id
    account_ids = {"adult": adult, "other-id": uuid4(), "other-name": adult}
    app = create_app(settings)
    app.state.settings = settings
    app.dependency_overrides[database_session] = lambda: SimpleNamespace(begin=nullcontext)

    def fake_principal(db, slug, token):
        if token == "teacher":
            raise AccessError(403, "ACCESS_DENIED", "Student session required.")
        if token not in account_ids:
            raise AccessError(401, "INVALID_SESSION", "Sign in first.")
        return SimpleNamespace(account=SimpleNamespace(
            id=account_ids[token],
            username_key="other-name" if token == "other-name" else TEAM_TESTING_RESEARCH_USERNAME,
        ))

    monkeypatch.setattr(engagement, "principal", fake_principal)

    def credentials(token):
        return {"Authorization": AUTH, "Cookie": f"lubna_t01={token}"}

    async def verify():
        async with AsyncClient(transport=ASGITransport(app=app), base_url=ORIGIN) as client:
            denied = await client.get("/")
            assert denied.status_code == 401
            page = await client.get("/", headers={"Authorization": AUTH})
            assert page.status_code == 200
            assert page.headers["Permissions-Policy"] == "camera=(self), microphone=()"
            assert (await client.get("/healthz")).headers["Permissions-Policy"] == "camera=(), microphone=()"
            assert (await client.get(f"{ASSETS}/camera-host.mjs", headers={"Authorization": AUTH})).status_code == 401
            for token, status in (("teacher", 403), ("other-id", 404), ("other-name", 404)):
                assert (await client.get(f"{ASSETS}/camera-host.mjs", headers=credentials(token))).status_code == status
            wrong_school = ASSETS.replace(SCHOOL, "synthetic-other")
            assert not settings.allows_hosted_camera_for("synthetic-other", adult, TEAM_TESTING_RESEARCH_USERNAME)
            assert (await client.get(f"{wrong_school}/camera-host.mjs", headers=credentials("adult"))).status_code == 404
            assert (await client.get("/t14-runtime/camera-host.mjs", headers=credentials("adult"))).status_code == 404
            assert (await client.get(f"{ASSETS}/unexpected", headers=credentials("adult"))).status_code == 404
            assert (await client.post(f"{ASSETS}/camera-host.mjs", headers=credentials("adult"))).status_code == 405
            for resource, content_type in engagement.RUNTIME_TYPES.items():
                response = await client.get(f"{ASSETS}/{resource}", headers=credentials("adult"))
                assert response.status_code == 200
                assert response.text == "synthetic camera artifact"
                assert response.headers["Content-Type"].split(";")[0] == content_type
                assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
                assert response.headers["Cache-Control"] == "no-store"
                assert response.headers["Permissions-Policy"] == "camera=(), microphone=()"

    asyncio.run(verify())
