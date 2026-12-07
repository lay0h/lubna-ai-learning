import asyncio
import json
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

from app.api.adaptive import T15_SKILLS
from app.config import Settings
from app.database.micro_challenges import MicroAssignment, MicroEvent
from app.services.micro_challenges import (
    CONTENT,
    Blueprint,
    HostedProvider,
    MockProvider,
    balance_variants,
    choose,
    fingerprint,
    grade,
    provider_for,
    render,
)

CV = "t13-class-balance"


class Provider:
    model = "test-provider"

    def __init__(self, reply):
        self.reply = reply

    def run(self, context):
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply(context) if callable(self.reply) else self.reply


@pytest.mark.parametrize(
    "reply",
    [
        "bad JSON",
        "[]",
        '{"variant":"made-up","storyline":"explorer","answer":0}',
        lambda c: json.dumps(
            {
                "variant": c["variants"][0]["id"],
                "storyline": "عنف ومحتوى ضار",
                "answer": 0,
            }
        ),
        lambda c: json.dumps(
            {"variant": c["variants"][0]["id"], "storyline": "mystery", "answer": 2}
        ),
        lambda c: json.dumps(
            {
                "variant": c["variants"][0]["id"],
                "storyline": "mystery",
                "answer": 0,
                "options": ["duplicate", "duplicate"],
            }
        ),
        TimeoutError(),
        OSError(),
    ],
)
def test_generation_failure_uses_verified_fallback(reply):
    plan = Blueprint(CV, "visual_intelligence", "independent", 1)
    public, private, provenance = choose(plan, set(), Provider(reply))
    assert provenance["validation"] == "generation-rejected-fallback"
    assert provenance["source"] == "authored"
    assert grade(public, private, private["answer"])[1:] == (1, 1)


def test_variants_are_fresh_across_roles_levels_and_presentation():
    start = Blueprint(CV, "visual_intelligence", "independent", 1)
    one, _, mock = choose(start, set(), MockProvider())
    assert mock["source"] == "mock-llm"
    no_key = Settings(t15_provider="hosted", _env_file=None)
    assert provider_for(no_key) is None
    two, scoring, info = choose(
        Blueprint(CV, "visual_intelligence", "followup", 2),
        {one["fingerprint"]},
        missing_key=True,
    )
    assert two["fingerprint"] != one["fingerprint"]
    assert info["validation"] == "missing-key-fallback"
    assert "answer" not in two
    assert scoring["answer"]["decision"] is not None
    all_used = {fingerprint(CV, case) for case in CONTENT[CV]}
    assert choose(start, all_used) is None
    assert choose(start, all_used, Provider(TimeoutError())) is None
    generated, reference, provenance = choose(start, all_used, MockProvider())
    assert provenance["case_id"].startswith("balanced-extra-")
    assert grade(generated, reference, reference["answer"])[1:] == (1, 1)
    all_used |= {fingerprint(CV, case) for case in balance_variants(start)}
    assert choose(start, all_used, MockProvider()) is None
    assert choose(Blueprint("unknown", "unknown", "independent", 1), set()) is None


@pytest.mark.parametrize("skill", list(T15_SKILLS))
@pytest.mark.parametrize("difficulty", [1, 2, 3])
@pytest.mark.parametrize("role", ["guided", "independent", "followup"])
def test_catalog_verifies_all_five_labs_roles_and_levels(skill, difficulty, role):
    spec = T15_SKILLS[skill]
    built = choose(
        Blueprint(skill, spec["labId"], role, difficulty), set(), MockProvider()
    )
    public, private, provenance = built
    assert public["hint_available"] == (role == "guided")
    assert all(
        len({item["label"] for item in part["options"]})
        == (0 if part["type"] == "number" else 3)
        for part in public["parts"]
    )
    assert len(public["parts"]) == difficulty
    assert grade(public, private, private["answer"])[1:] == (difficulty, difficulty)
    assert provenance["validation"] == "verified-closed-variant"


def test_hosted_http_adapter_sends_only_template_context(monkeypatch):
    class DummyResponse:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self, _):
            return json.dumps(
                {
                    "choices": [
                        {
                            "message": {
                                "content": '{"variant":"x","storyline":"mystery","answer":0}',
                            }
                        }
                    ]
                }
            ).encode()

    class DummyOpener:
        def open(self, request, timeout):
            assert timeout == 3.0
            assert request.headers["Authorization"] == "Bearer synthetic-provider-key"
            assert (
                json.loads(request.data)["messages"][1]["content"] == '{"lab": "demo"}'
            )
            return DummyResponse()

    monkeypatch.setattr("urllib.request.build_opener", lambda *_: DummyOpener())
    result = HostedProvider(
        "https://fixture.example/completions", "mock-name", "synthetic-provider-key"
    ).run({"lab": "demo"})
    assert json.loads(result)["variant"] == "x"
    with pytest.raises(ValueError):
        Settings(t15_url="http://fixture.example/completions")


def test_numeric_part_uses_server_reference():
    case = CONTENT[CV][3]
    public, private, _ = render(
        Blueprint(CV, "visual_intelligence", "guided", 1), case, "rescue"
    )
    assert public["parts"][0]["type"] == "number"
    assert grade(public, private, {"decision": "03"})[1:] == (1, 1)
    assert grade(public, private, {"decision": "2"})[1:] == (0, 1)
    with pytest.raises(ValueError):
        grade(public, private, {"decision": "infinite"})


def test_partial_credit_and_protected_answer_shape():
    case, reference, _ = choose(
        Blueprint(CV, "visual_intelligence", "independent", 3), set()
    )
    correct = reference["answer"]
    wrong = next(
        opt["id"]
        for opt in case["parts"][0]["options"]
        if opt["id"] != correct["decision"]
    )
    _, score, maximum = grade(case, reference, {**correct, "decision": wrong})
    assert (score, maximum) == (2, 3)
    with pytest.raises(ValueError):
        grade(case, reference, {**correct, "clues": ["c0", "c0"]})


def test_micro_journey_uses_database_scope_replay_and_t13_policy(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    settings = settings.model_copy(update={"t15_provider": "hosted"})

    def private(mission):
        with Session(engine) as db:
            return db.get(MicroAssignment, UUID(mission["id"])).scoring["answer"]

    async def scenario():
        async with client_for(settings) as client:
            a = authorization(
                (await sign_in(client, alpha, "student"))["session_token"]
            )
            b = authorization((await sign_in(client, beta, "student"))["session_token"])

            async def serve(school, headers, skill=CV, **body):
                reply = await client.post(
                    path(school, f"learning/micro/skills/{skill}/next"),
                    headers=headers,
                    json=body,
                )
                assert reply.status_code == 200, reply.text
                return reply.json()

            async def submit(school, headers, mission, *, answers=None, event=None):
                resource = path(
                    school, f"learning/micro/assignments/{mission['id']}/attempts"
                )
                req = {
                    "event": event or str(uuid4()),
                    "answers": answers or private(mission),
                }
                return await client.post(resource, headers=headers, json=req)

            def read(school, skill=CV):
                return path(school, f"learning/adaptive/skills/{skill}")

            pixel = await client.post(
                path(alpha, "learning/lessons/how-ai-sees/start"), headers=a
            )
            assert pixel.status_code == 200, pixel.text
            progress = pixel.json()
            scene = path(alpha, f"learning/progress/{progress['id']}/checkpoint")
            did_open = await client.patch(
                scene, headers=a, json={"scene": "practice", "revision": 1}
            )
            assert did_open.status_code == 200, did_open.text
            item = progress["lesson"]["items"][0]
            pixels = await client.post(
                path(alpha, f"learning/progress/{progress['id']}/attempts"),
                headers=a,
                json={
                    "event": str(uuid4()),
                    "revision": 2,
                    "item": item["id"],
                    "answer": item["target"],
                },
            )
            assert pixels.status_code == 200, pixels.text
            assert (await client.get(read(alpha, "VI-02"), headers=a)).json()[
                "independent_observations"
            ] == 0

            first = await serve(alpha, a)
            assert first["fallback"] and first["source"] == "authored"
            assert first["challenge"]["mode"] == "independent"
            assert "scoring" not in first and "answer" not in first["challenge"]
            assert first == await serve(alpha, a)
            assert (await client.get(read(alpha), headers=a)).json()[
                "independent_observations"
            ] == 0
            hint_route = path(alpha, f"learning/micro/assignments/{first['id']}/hints")
            problem(
                await client.post(hint_route, headers=a, json={"event": str(uuid4())}),
                409,
                "INDEPENDENT_NO_HINT",
            )
            key = private(first)
            wrong = next(
                o["id"]
                for o in first["challenge"]["parts"][0]["options"]
                if o["id"] != key["decision"]
            )
            event_id = str(uuid4())
            replies = await asyncio.gather(
                *(
                    submit(alpha, a, first, answers={"decision": wrong}, event=event_id)
                    for _ in range(2)
                )
            )
            assert all(r.status_code == 200 for r in replies)
            assert replies[0].json() == replies[1].json()
            result = replies[0].json()
            assert result["recommendation"]["action"] == "alternative_explanation"
            assert result["independent_observations"] == 1
            problem(
                await submit(alpha, a, first, event=event_id), 409, "EVENT_CONFLICT"
            )
            registered = await client.post(
                path(alpha, "auth/student/register"),
                json={
                    "username": "different",
                    "password": "A different synthetic passphrase",
                    "classroom_code": alpha.classroom_code,
                },
            )
            assert registered.status_code == 201, registered.text
            other_same_school = authorization(registered.json()["session_token"])
            problem(
                await submit(
                    alpha, other_same_school, first, answers={"decision": wrong}
                ),
                404,
                "CHALLENGE_NOT_FOUND",
            )
            problem(
                await submit(beta, b, first, answers={"decision": wrong}),
                404,
                "CHALLENGE_NOT_FOUND",
            )
            retry = (await submit(alpha, a, first)).json()
            assert (
                retry["evidence_kind"] == "formative"
                and retry["independent_observations"] == 1
            )
            support = await serve(alpha, a, after=first["id"])
            assert support["challenge"]["mode"] == "guided"
            assert support["instruction"]["explanation"]
            assert support == await serve(alpha, a, after=first["id"])
            hint = await client.post(
                path(alpha, f"learning/micro/assignments/{support['id']}/hints"),
                headers=a,
                json={"event": str(uuid4())},
            )
            assert hint.status_code == 200 and hint.json()["hint"]
            guided = (await submit(alpha, a, support)).json()
            assert guided["evidence_kind"] == "guided" and guided["hints_used"] == 1
            assert guided["mastery_probability"] == result["mastery_probability"]
            assert guided["recommendation"]["reason"] == "guided_practice_completed"
            fresh = await serve(alpha, a, after=support["id"])
            assert fresh["challenge"]["instructions"] not in {
                first["challenge"]["instructions"],
                support["challenge"]["instructions"],
            }
            recheck = (await submit(alpha, a, fresh)).json()
            assert recheck["independent_observations"] == 2
            assert recheck["mastery_probability"] > guided["mastery_probability"]
            reflection = await client.post(
                path(alpha, f"learning/micro/assignments/{fresh['id']}/reflection"),
                headers=a,
                json={"event": str(uuid4()), "text": "أريد دليلًا ثانيًا"},
            )
            assert (
                reflection.status_code == 200
                and not reflection.json()["mastery_eligible"]
            )
            assert (await client.get(read(alpha), headers=a)).json()[
                "independent_observations"
            ] == 2
            check = None
            for index in range(2):
                check = await serve(
                    beta, b, **({"after": check["id"]} if index else {})
                )
                strong = (await submit(beta, b, check)).json()
                assert strong["independent_observations"] == index + 1
                assert strong["recommendation"]["action"] == (
                    "independent_check" if not index else "harder_challenge"
                )
            harder = await serve(beta, b, after=check["id"])
            assert harder["challenge"]["difficulty"] == 2
            assert strong["recommendation"]["approval_required_for_major_unlock"]
            assert not strong["recommendation"]["curriculum_unlock_granted"]
            parts = private(harder)
            wrong_decision = next(
                o["id"]
                for o in harder["challenge"]["parts"][0]["options"]
                if o["id"] != parts["decision"]
            )
            partial = (
                await submit(
                    beta, b, harder, answers={**parts, "decision": wrong_decision}
                )
            ).json()
            assert partial["score"] == 1 and partial["evidence_kind"] == "formative"
            assert partial["independent_observations"] == 2
            for skill in set(T15_SKILLS) - {CV}:
                item = await serve(beta, b, skill)
                assert (await submit(beta, b, item)).json()[
                    "independent_observations"
                ] == 1
                assert (await client.get(read(beta, skill), headers=b)).json()[
                    "independent_observations"
                ] == 1

    asyncio.run(scenario())
    with Session(engine) as db:
        saved = db.scalars(
            select(MicroEvent).where(MicroEvent.kind == "reflection")
        ).one()
        assert set(saved.request) == {"digest"}
        assert "أريد دليلًا ثانيًا" not in str(saved.outcome)
