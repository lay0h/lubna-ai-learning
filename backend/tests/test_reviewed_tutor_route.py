from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError
from starlette.requests import Request

from app.api import tutor
from app.config import TEAM_TESTING_RESEARCH_USERNAME, TEAM_TESTING_SCHOOL_SLUG, Settings
from app.main import create_app
from app.services.access_errors import AccessError


def config(tmp_path, **overrides):
    return Settings(_env_file=None, **{
        "team_testing": True,
        "database_url": "postgresql://runtime@127.0.0.1/lubna_preview_team_rag",
        "migration_database_url": "postgresql://owner@127.0.0.1/lubna_preview_team_rag",
        "t04_reviewed_rag_dir": tmp_path,
        "t04_reviewed_rag_student_id": uuid4(),
        "t04_local_model_port": 18044,
        "t04_reviewed_rag_embedding_port": 18047,
        **overrides,
    })


@pytest.mark.parametrize("overrides", [
    {"team_testing": False},
    {"hosted_team_testing": True},
    {"full_journey_preview": True},
    {"database_url": "postgresql://runtime@example.invalid/lubna_preview_team_rag"},
    {"t04_reviewed_rag_student_id": None},
    {"t04_reviewed_rag_embedding_port": None},
    {"t04_reviewed_rag_provider": "openai"},
    {"t04_reviewed_rag_external_authorized": True},
])
def test_research_tutor_rejects_incomplete_or_nonlocal_configuration(tmp_path, overrides):
    with pytest.raises(RuntimeError):
        create_app(config(tmp_path, **overrides))


def test_research_bundle_is_not_a_flutter_static_asset(tmp_path):
    with pytest.raises(RuntimeError, match="outside the static web directory"):
        create_app(config(tmp_path / "bundle", flutter_web_dir=tmp_path))
    app = create_app(config(tmp_path))
    path = "/v1/schools/{school_slug}/learning/tutor/v1/question"
    assert path in app.openapi()["paths"]


def test_research_route_uses_only_reserved_adult_and_opaque_internal_session(tmp_path, monkeypatch):
    settings = config(tmp_path)
    student = SimpleNamespace(
        account=SimpleNamespace(id=settings.t04_reviewed_rag_student_id, username_key=TEAM_TESTING_RESEARCH_USERNAME),
        session=SimpleNamespace(id=uuid4()),
    )
    seen = []
    service = SimpleNamespace(respond=lambda **kwargs: seen.append(kwargs) or {"mode": "rag"})
    app = SimpleNamespace(state=SimpleNamespace(settings=settings, reviewed_tutor=service))
    request = Request({"type": "http", "app": app})
    db = SimpleNamespace(begin=nullcontext)
    data = tutor.Question(question="وش البكسل؟", world="visual_intelligence", turn_id=uuid4())
    monkeypatch.setattr(tutor, "principal", lambda *_: student)
    monkeypatch.setattr(tutor, "_reviewed_mode", lambda *_: "general_learning")

    def ask(school_slug=TEAM_TESTING_SCHOOL_SLUG):
        return tutor.ask(school_slug, "example-bearer", db, data, request)

    assert ask()["mode"] == "rag"
    assert seen == [{
        "question": data.question, "world": data.world, "turn_id": data.turn_id,
        "session_token": str(student.session.id), "mode": "general_learning",
    }]

    with pytest.raises(AccessError, match="ACCESS_DENIED"):
        ask("other-school")
    student.account.username_key = "student"
    with pytest.raises(AccessError, match="ACCESS_DENIED"):
        ask()
    student.account.username_key = TEAM_TESTING_RESEARCH_USERNAME
    student.account.id = uuid4()
    with pytest.raises(AccessError, match="ACCESS_DENIED"):
        ask()
    assert len(seen) == 1


def test_research_route_blocks_saved_activity_without_accepting_client_mode(tmp_path, monkeypatch):
    with pytest.raises(ValidationError):
        tutor.Question.model_validate({"question": "وش البكسل؟", "mode": "general_learning"})

    settings = config(tmp_path)
    student = SimpleNamespace(account=SimpleNamespace(
        id=settings.t04_reviewed_rag_student_id, username_key=TEAM_TESTING_RESEARCH_USERNAME,
    ))
    monkeypatch.setattr(tutor, "principal", lambda *_: student)
    row = SimpleNamespace(lesson="ai-around-me", completed=True, scene="visual",
                          visual_plan={"index": 0, "steps": [{"phase": "synthesis"}]})
    monkeypatch.setattr(tutor, "scoped_rows", lambda *_: {row.lesson: row})
    request = Request({"type": "http", "app": SimpleNamespace(state=SimpleNamespace(settings=settings))})
    reply = tutor.ask(
        TEAM_TESTING_SCHOOL_SLUG, "example-bearer", SimpleNamespace(begin=nullcontext),
        tutor.Question(question="وش الجواب؟"), request,
    )
    assert reply["mode"] == "independent_assessment"
    assert reply["source"] is None and reply["turn_id"] is None


def test_pending_server_assessment_blocks_research_tutor(monkeypatch):
    monkeypatch.setattr(tutor, "scoped_rows", lambda *_: {})
    monkeypatch.setattr(tutor, "bind_student_assessment", lambda *_args, **_kwargs: True)
    member = SimpleNamespace(id=uuid4(), school_id=uuid4(), classroom_id=uuid4())
    student = SimpleNamespace(membership=member)
    assert tutor._reviewed_mode(SimpleNamespace(scalar=lambda _: True), student) == "independent_assessment"
    assert tutor._reviewed_mode(SimpleNamespace(scalar=lambda _: False), student) == "general_learning"
