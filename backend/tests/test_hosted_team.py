import asyncio
from base64 import b64encode
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import ValidationError
from test_hosted_demo import ORIGIN, SCHOOL, demo_settings

from app.main import create_app
from app.services.reviewed_rag_index import CORPUS_HASH

REVIEW_SECRET = uuid4().hex + uuid4().hex
AUTH = "Basic " + b64encode(f"labna-team:{REVIEW_SECRET}".encode()).decode()
REVIEWED_QUESTION = "ما هو البكسل؟"


def team_settings(tmp_path, **overrides):
    fields = {
        "hosted_team_testing": True,
        "hosted_team_access_password": REVIEW_SECRET,
        "cv_dataset_root": tmp_path / "data",
        "cv_model_dir": tmp_path / "models",
        "cv_storage_project_url": "https://fixture.supabase.co",
        "cv_storage_publishable_key": "fixture-publishable",
        "cv_storage_email": "fixture@example.test",
        "cv_storage_password": uuid4().hex,
        "t04_hosted_url": "https://model.example.test/v1/chat/completions",
        "t04_hosted_model": "fixture-model",
        "t04_hosted_api_key": uuid4().hex,
    }
    return demo_settings(tmp_path, **(fields | overrides))


def reviewed_settings(tmp_path, **overrides):
    private_bundle = tmp_path / "private-review"
    private_bundle.mkdir(exist_ok=True)
    fields = {
        "t04_hosted_mode": "reviewed",
        "t04_hosted_url": None,
        "t04_hosted_model": None,
        "t04_hosted_api_key": None,
        "t04_reviewed_rag_provider": "openai",
        "t04_reviewed_rag_dir": private_bundle,
        "t04_reviewed_rag_student_id": uuid4(),
        "t04_reviewed_rag_openai_key": uuid4().hex,
        "t04_reviewed_rag_external_authorized": True,
        "t04_reviewed_rag_hosted_corpus_sha256": CORPUS_HASH,
        "t04_reviewed_rag_hosted_questions": (REVIEWED_QUESTION,),
    }
    return team_settings(tmp_path, **(fields | overrides))


def test_hosted_team_requires_synthetic_tenant_and_private_configuration(tmp_path):
    with pytest.raises(RuntimeError, match="dedicated synthetic-render"):
        create_app(team_settings(tmp_path, hosted_demo_school_slug="synthetic-other"))
    with pytest.raises(RuntimeError, match="private storage"):
        create_app(team_settings(tmp_path, cv_storage_password=None))
    with pytest.raises(RuntimeError, match="same Supabase project"):
        create_app(team_settings(tmp_path, cv_storage_project_url="https://foreign.supabase.co"))
    with pytest.raises(RuntimeError, match="outside the static"):
        create_app(team_settings(tmp_path, flutter_web_dir=tmp_path))
    with pytest.raises(RuntimeError, match="random printable"):
        create_app(team_settings(tmp_path, hosted_team_access_password="short"))


@pytest.mark.parametrize(
    "field", ["t04_hosted_url", "t04_hosted_model", "t04_hosted_api_key"]
)
def test_hosted_tutor_provider_requires_complete_configuration(
    tmp_path, field
):
    with pytest.raises(RuntimeError, match="provider mode requires"):
        create_app(team_settings(tmp_path, t04_hosted_mode="provider", **{field: None}))


def test_hosted_tutor_retrieval_still_requires_private_storage(tmp_path):
    with pytest.raises(RuntimeError, match="private storage"):
        create_app(team_settings(
            tmp_path,
            t04_hosted_mode="retrieval",
            cv_storage_password=None,
        ))


def test_hosted_release_supports_starting_with_tutor_and_camera_disabled(tmp_path):
    config = team_settings(
        tmp_path,
        t04_hosted_mode="disabled",
        t04_hosted_url=None,
        t04_hosted_model=None,
        t04_hosted_api_key=None,
    )
    paths = create_app(config).openapi()["paths"]
    assert "/v1/schools/{school_slug}/learning/tutor/v1/question" not in paths
    assert not any("/t14-research/" in path for path in paths)
    assert "/v1/schools/{school_slug}/learning/worlds" in paths
    assert "/v1/schools/{school_slug}/learning/micro/skills/{skill_id}/next" in paths
    with pytest.raises(RuntimeError, match="only to the reviewed hosted profile"):
        create_app(config.model_copy(update={"t04_reviewed_rag_hosted_corpus_sha256": CORPUS_HASH}))


@pytest.mark.parametrize("overrides", [
    {"hosted_team_testing": False},
    {"t04_hosted_mode": "retrieval"},
    {"t04_reviewed_rag_external_authorized": False},
    {"t04_reviewed_rag_provider": "local"},
    {"t04_reviewed_rag_openai_key": None},
    {"t04_reviewed_rag_dir": None},
    {"t04_reviewed_rag_student_id": None},
    {"t04_reviewed_rag_hosted_corpus_sha256": None},
    {"t04_reviewed_rag_hosted_corpus_sha256": "0" * 64},
    {"t04_reviewed_rag_hosted_questions": ()},
])
def test_hosted_reviewed_tutor_requires_exact_corpus_and_explicit_provider_approval(
    tmp_path, overrides,
):
    with pytest.raises((RuntimeError, ValidationError)):
        create_app(reviewed_settings(tmp_path, **overrides))


def test_hosted_reviewed_tutor_registers_existing_route_without_legacy_provider(tmp_path):
    app = create_app(reviewed_settings(tmp_path))
    assert "/v1/schools/{school_slug}/learning/tutor/v1/question" in app.openapi()["paths"]


def test_hosted_reviewed_tutor_accepts_one_dedicated_private_bundle_source(tmp_path):
    fields = {
        "t04_reviewed_rag_dir": None,
        "t04_reviewed_rag_storage_email": "review-reader@example.test",
        "t04_reviewed_rag_storage_password": uuid4().hex,
    }
    app = create_app(reviewed_settings(tmp_path, **fields))
    assert "/v1/schools/{school_slug}/learning/tutor/v1/question" in app.openapi()["paths"]

    for invalid in (
        {"t04_reviewed_rag_storage_password": None},
        {"t04_reviewed_rag_dir": tmp_path / "mount"},
        {"t04_reviewed_rag_storage_email": "FIXTURE@example.test"},
        {"t04_hosted_mode": "retrieval"},
    ):
        with pytest.raises(RuntimeError):
            create_app(reviewed_settings(tmp_path, **(fields | invalid)))


@pytest.mark.parametrize("unsafe", [
    {"team_testing": True}, {"full_journey_preview": True},
    {"t04_local_model_port": 18044}, {"t14_adult_research_student_id": uuid4()},
    {"migration_database_url": "postgresql://local@127.0.0.1/fixture"},
])
def test_hosted_team_cannot_enable_local_or_research_modes(tmp_path, unsafe):
    with pytest.raises(RuntimeError, match="classroom mode"):
        create_app(team_settings(tmp_path, **unsafe))


@pytest.mark.parametrize("tutor_mode", ["provider", "retrieval"])
def test_hosted_team_protects_all_routes_before_app_auth(tmp_path, tutor_mode):
    provider_fields = {}
    if tutor_mode == "retrieval":
        provider_fields = dict(
            t04_hosted_url=None, t04_hosted_model=None, t04_hosted_api_key=None
        )
    config = team_settings(tmp_path, t04_hosted_mode=tutor_mode, **provider_fields)
    app = create_app(config)
    app.state.settings = config
    base = f"/v1/schools/{SCHOOL}/learning"

    async def scenario():
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN.replace("https:", "http:"),
        ) as client:
            assert (await client.get("/healthz", headers={"Host": "127.0.0.1"})).status_code == 200
            denied = await client.get(f"{base}/worlds")
            assert denied.status_code == 401
            assert denied.headers["WWW-Authenticate"].startswith("Basic")
            assert denied.headers["Cache-Control"] == "no-store"
            foreign = await client.get(f"{base}/worlds", headers={
                "Host": "foreign.test", "X-Forwarded-Host": ORIGIN.split("//")[1],
                "Authorization": AUTH,
            })
            assert foreign.status_code == 404
            other_school = await client.get(
                "/v1/schools/synthetic-other/learning/worlds",
                headers={"Authorization": AUTH},
            )
            assert other_school.status_code == 404
            assert other_school.json()["code"] == "DEMO_UNAVAILABLE"
            allowed = {"Authorization": AUTH}
            # With no database lifespan these registered, protected routes reach
            # the regular T01 dependency and return its connection error.
            for method, path in [
                ("GET", f"{base}/worlds"),
                ("GET", f"{base}/discovery/v1/da-01/evidence"),
                ("POST", f"{base}/lessons/vi-train-model/start"),
                ("POST", f"{base}/language/v1/ll-01"),
                ("GET", f"{base}/detective/v2/stations/t11v2-science/result"),
                ("GET", f"{base}/prompt-lab/v2/stations/different-prompts/result"),
                ("POST", f"{base}/tutor/v1/question"),
                ("GET", f"/v1/schools/{SCHOOL}/cv/status"),
                ("GET", f"/v1/schools/{SCHOOL}/teacher/classrooms/{uuid4()}/dashboard"),
            ]:
                response = await client.request(method, path, headers=allowed)
                assert response.status_code == 503, (path, response.status_code)
                assert response.headers["Permissions-Policy"] == "camera=(), microphone=()"
            docs = await client.get("/docs", headers=allowed)
            assert docs.status_code == 200
            assert docs.headers["Cache-Control"] == "no-store"

    asyncio.run(scenario())
