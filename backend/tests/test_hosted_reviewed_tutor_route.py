import asyncio
from contextlib import nullcontext
from types import SimpleNamespace
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from test_hosted_demo import ORIGIN, SCHOOL
from test_hosted_team import AUTH, REVIEWED_QUESTION, reviewed_settings

from app.api import tutor
from app.config import TEAM_TESTING_RESEARCH_USERNAME
from app.main import create_app
from app.services.access_errors import invalid_session
from app.services.reviewed_rag import ProviderUnavailable, ReviewedTutor


def test_hosted_reviewed_tutor_checks_team_session_approval_and_checkpoint(tmp_path, monkeypatch):
    settings = reviewed_settings(tmp_path)
    app = create_app(settings)
    app.state.settings = settings
    app.state.t01_sessions = lambda: nullcontext(SimpleNamespace(info={}, begin=nullcontext))
    adult = SimpleNamespace(
        account=SimpleNamespace(
            id=settings.t04_reviewed_rag_student_id,
            username_key=TEAM_TESTING_RESEARCH_USERNAME,
        ),
        membership=SimpleNamespace(role="student", id=uuid4(), classroom_id=uuid4(), school_id=uuid4()),
        session=SimpleNamespace(id=uuid4()),
    )
    pending_rows = {}
    embedded, generated = [], []
    provider_failed = False

    def principal(_db, _school, token):
        if token != "fixture-reviewed-session":
            raise invalid_session()
        return adult

    def embed(question):
        embedded.append(question)
        if provider_failed:
            raise ProviderUnavailable()
        return [1.0]

    def generate(messages):
        generated.append(messages)
        return "البكسل مربع صغير."

    def reject_legacy(*_args, **_kwargs):
        pytest.fail("The hosted reviewed tutor invoked legacy retrieval.")

    index = SimpleNamespace(
        config={"system_prompt": "Synthetic fixture", "privacy_terms": [], "injection_patterns": []},
        rank=lambda *_: [{
            "chunk_id": "fixture-source", "text": "البكسل\nمربع صغير.",
            "source_reference": "https://example.test/source",
        }],
    )
    app.state.reviewed_tutor = ReviewedTutor(index, SimpleNamespace(embed=embed, generate=generate))
    monkeypatch.setattr(tutor, "principal", principal)
    monkeypatch.setattr(tutor, "scoped_rows", lambda *_: pending_rows)
    monkeypatch.setattr(tutor, "bind_student_assessment", lambda *_args, **_kwargs: False)
    monkeypatch.setattr(tutor, "respond", reject_legacy)

    async def scenario():
        nonlocal provider_failed
        path = f"/v1/schools/{SCHOOL}/learning/tutor/v1/question"
        approved = {"question": REVIEWED_QUESTION, "world": "visual_intelligence"}
        team_headers = {"Authorization": AUTH, "Origin": ORIGIN}
        private_headers = {**team_headers, "Cookie": "lubna_t01=fixture-reviewed-session"}
        async with AsyncClient(
            transport=ASGITransport(app=app), base_url=ORIGIN.replace("https:", "http:"),
        ) as client:
            team_denied = await client.post(path, json=approved, headers={"Origin": ORIGIN})
            assert team_denied.status_code == 401 and team_denied.json()["code"] == "TEAM_AUTH_REQUIRED"
            session_denied = await client.post(path, json=approved, headers=team_headers)
            assert session_denied.status_code == 401 and session_denied.json()["code"] == "INVALID_SESSION"
            wrong_school = await client.post(
                path.replace(SCHOOL, "synthetic-other"), json=approved, headers=private_headers,
            )
            assert wrong_school.status_code == 404 and wrong_school.json()["code"] == "DEMO_UNAVAILABLE"
            account_id = adult.account.id
            adult.account.id = uuid4()
            assert (await client.post(path, json=approved, headers=private_headers)).status_code == 403
            adult.account.id = account_id
            adult.account.username_key = "student"
            assert (await client.post(path, json=approved, headers=private_headers)).status_code == 403
            adult.account.username_key = TEAM_TESTING_RESEARCH_USERNAME

            unapproved = await client.post(path, json={
                **approved, "question": REVIEWED_QUESTION + " وهل له ألوان؟",
            }, headers=private_headers)
            assert unapproved.status_code == 200 and unapproved.json()["action"] == "question_not_approved"
            assert unapproved.json()["source"] is None and not unapproved.json()["sources"]

            pending_rows["ai-around-me"] = SimpleNamespace(
                lesson="ai-around-me", completed=True, scene="visual",
                visual_plan={"index": 0, "steps": [{"phase": "synthesis"}]},
            )
            protected = await client.post(path, json=approved, headers=private_headers)
            assert protected.status_code == 200 and protected.json()["mode"] == "independent_assessment"
            assert protected.json()["source"] is None and not embedded and not generated
            pending_rows.clear()

            answer = await client.post(path, json=approved, headers=private_headers)
            assert answer.status_code == 200 and answer.json()["mode"] == "rag"
            assert answer.json()["source"]["id"] == "fixture-source"
            assert embedded == [REVIEWED_QUESTION] and len(generated) == 1
            assert "fixture-reviewed-session" not in repr(generated)

            provider_failed = True
            failure = await client.post(path, json=approved, headers=private_headers)
            assert failure.status_code == 200 and failure.json()["action"] == "unavailable"
            assert failure.json()["source"] is None and len(generated) == 1

    asyncio.run(scenario())
