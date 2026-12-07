import asyncio
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

from app.api.adaptive import ACTIVE_SKILLS
from app.api.learning import release
from app.config import Settings
from app.database.micro_challenges import MicroAssignment
from app.database.models import Account, ClassroomMembership, School
from app.services.adaptive_learning import (
    BKT,
    DifficultyBounds,
    LearningEvidence,
    estimate,
    recommend,
)
from app.services.passwords import hash_password
from app.services.t03_skill_catalog import activity_skills

START = datetime(2026, 1, 1, tzinfo=UTC)
SKILL = "t13-class-balance"


def evidence(i=1, **changes):
    event = LearningEvidence(
        str(i),
        "student",
        "visual_intelligence",
        "class-balance",
        f"item-{i}",
        SKILL,
        SKILL,
        "v1",
        1,
        1,
        True,
        0,
        START + timedelta(minutes=i),
        "independent",
    )
    return replace(event, **changes)


def profile(*events):
    return estimate("student", SKILL, events)


def test_bkt_correct_and_incorrect_posteriors():
    model = BKT()
    assert model.update(0.20, True) == pytest.approx((0.5294117647, 0.60))
    assert model.update(0.20, False) == pytest.approx((0.0303030303, 0.1757575758))
    assert model.update(0, True) == (0.0, 0.15)
    assert model.update(1, False) == (1.0, 1.0)
    assert BKT(initial=0, learn=1).update(0, False) == (0.0, 1.0)


@pytest.mark.parametrize(
    "parameters",
    [
        {"initial": -0.01},
        {"learn": 1.01},
        {"initial": float("nan")},
        {"guess": 0},
        {"slip": 1},
        {"guess": 0.7, "slip": 0.4},
    ],
)
def test_invalid_bkt_parameters(parameters):
    with pytest.raises(ValueError):
        BKT(**parameters)


def test_replayed_late_conflicting_and_resubmitted_challenges():
    one, two = evidence(), evidence(2)
    assert profile(two, one, two) == profile(one, two)
    with pytest.raises(ValueError, match="Conflicting"):
        profile(one, replace(one, correct=False))
    replay = evidence(3, challenge_id=one.challenge_id)
    retry = evidence(4, attempt_index=2)
    assert profile(one, replay, retry).independent_count == 1
    assert (
        profile(
            evidence(5, hints_used=1), evidence(6, challenge_id="item-5")
        ).independent_count
        == 0
    )
    assert (
        profile(
            evidence(7, evidence_kind="formative"), evidence(8, challenge_id="item-7")
        ).independent_count
        == 0
    )


def test_cold_start_non_assessment_and_separate_skills():
    assert recommend(profile()).reason == "cold_start"
    done = evidence(evidence_kind="completion", correct=None)
    hinted = evidence(2, hints_used=2)
    assert profile(done, hinted).mastery == BKT().initial
    assert recommend(profile(done, hinted)).action == "guided_practice"
    other_skill = evidence(skill_id="different")
    assert estimate("student", "different", [other_skill]).mastery > profile().mastery
    for outside in (other_skill, evidence(membership_id="other")):
        with pytest.raises(ValueError, match="outside"):
            profile(outside)


@pytest.mark.parametrize(
    "change",
    [
        {"event_id": ""},
        {"correct": 1},
        {"correct": None},
        {"attempt_index": 0},
        {"hints_used": -1},
        {"difficulty": 4},
        {"timestamp": datetime(2026, 1, 1)},
        {"evidence_kind": "camera"},
        {"evidence_kind": "completion"},
        {"schema_version": 2},
    ],
)
def test_invalid_or_missing_evidence(change):
    with pytest.raises(ValueError):
        evidence(**change)
    with pytest.raises(TypeError):
        LearningEvidence(**change)


def test_personalized_recommendations_reassessment_bounds_and_approval():
    wrong = evidence(correct=False)
    repeat = evidence(2, correct=False, hints_used=2, evidence_kind="formative")
    guided = evidence(3, evidence_kind="guided")
    reassessment = evidence(4)
    first = recommend(profile(wrong))
    assert first.action == "alternative_explanation"
    assert recommend(profile(wrong, repeat)).action == "guided_practice"
    next_check = recommend(profile(wrong, repeat, guided))
    assert next_check.reason == "guided_practice_completed"
    assert set(next_check.excluded_challenge_ids) == {"item-1", "item-2", "item-3"}
    after = profile(wrong, repeat, guided, reassessment)
    assert after.mastery > profile(wrong, repeat, guided).mastery
    assert recommend(after).reason == "fresh_evidence_needed"
    assert recommend(after) == recommend(after)
    strong = profile(evidence(), evidence(2))
    hard = recommend(strong, DifficultyBounds(1, 2), interest="football")
    assert (hard.action, hard.difficulty, hard.example_theme) == (
        "harder_challenge",
        2,
        "football",
    )
    assert recommend(strong, DifficultyBounds(1, 1)).difficulty == 1
    assert recommend(profile(wrong, repeat), DifficultyBounds(2, 3)).difficulty == 2
    assert (
        hard.approval_required_for_major_unlock and not hard.curriculum_unlock_granted
    )


def test_t03_reference_mapping_agrees_with_published_evidence_catalog():
    for skill_id, skill in ACTIVE_SKILLS.items():
        expected = skill["t03"]
        lesson = release()["lessons"][expected["lesson"]]
        assert lesson["objectiveId"] == skill_id
        assert lesson["activity"] == expected["activity"]
        mapping = activity_skills(
            expected["lesson"], expected["activity"], "1.0.0", "1.0.0"
        )
        assert mapping.skill_for(lesson["objectiveId"]) == skill_id
        assert mapping.scoring_version == lesson.get(
            "rubric", f"t03:1.0.0:{expected['lesson']}"
        )
        assert mapping.difficulty == expected["difficulty"]
        assert mapping.legacy_kind == expected["kind"]


def test_settings_validates_classroom_difficulty(monkeypatch):
    classroom = uuid4()
    monkeypatch.setenv(
        "LUBNA_ADAPTIVE_CLASSROOM_BOUNDS",
        f'{{"{classroom}":{{"minimum":1,"maximum":1}}}}',
    )
    assert Settings().adaptive_classroom_bounds[classroom] == DifficultyBounds(1, 1)


def test_adaptive_api_uses_own_persisted_evidence_and_safe_approval_gate(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    password = "Another synthetic passphrase"
    with Session(engine) as db, db.begin():
        school = db.scalar(select(School).where(School.slug == alpha.slug))
        for username, classroom in zip(
            ("other-student", "other-class"), alpha.classroom_ids, strict=True
        ):
            account = Account(
                school_id=school.id,
                username=username,
                username_key=username,
                role="student",
                display_name=username,
                password_hash=hash_password(password),
            )
            db.add(account)
            db.flush()
            db.add(
                ClassroomMembership(
                    school_id=school.id,
                    classroom_id=classroom,
                    account_id=account.id,
                    role="student",
                )
            )
    settings = settings.model_copy(
        update={
            "t15_provider": "bank",
            "adaptive_classroom_bounds": {
                alpha.classroom_ids[0]: DifficultyBounds(1, 1)
            },
        }
    )

    async def scenario():
        async with client_for(settings) as client:
            owner = authorization(
                (await sign_in(client, alpha, "student"))["session_token"]
            )
            base = path(alpha, "learning")
            endpoint = f"{base}/adaptive/skills/DA-01"
            initial = await client.get(endpoint, headers=owner)
            assert initial.status_code == 200, initial.text
            assert initial.headers["cache-control"] == "no-store"
            assert initial.json()["independent_observations"] == 0
            assert initial.json()["next_item_id"] == "voice-assistant"
            started = await client.post(
                f"{base}/lessons/ai-around-me/start", headers=owner
            )
            assert started.status_code == 200, started.text
            resource = f"{base}/progress/{started.json()['id']}"
            response = await client.patch(
                f"{resource}/checkpoint",
                headers=owner,
                json={"scene": "practice", "revision": 1},
            )
            assert response.status_code == 200, response.text
            assert (await client.get(endpoint, headers=owner)).json() == initial.json()
            items = release()["lessons"]["ai-around-me"]["items"]
            for item in items[:2]:
                data = {
                    "event": str(uuid4()),
                    "item": item["id"],
                    "revision": response.json().get("progress", response.json())[
                        "revision"
                    ],
                    "answer": item["answer"],
                }
                response = await client.post(
                    f"{resource}/attempts", headers=owner, json=data
                )
                assert response.status_code == 200, response.text
                assert (
                    await client.post(f"{resource}/attempts", headers=owner, json=data)
                ).status_code == 200

            updated = (await client.get(endpoint, headers=owner)).json()
            assert updated["independent_observations"] == 2
            assert (
                updated["mastery_probability"] > initial.json()["mastery_probability"]
            )
            assert updated["recommendation"]["difficulty"] == 1
            assert updated["next_item_id"] == items[2]["id"]
            assert updated["recommendation"]["curriculum_unlock_granted"] is False
            assert updated == (await client.get(endpoint, headers=owner)).json()

            # Revisit a T03 item with a new event ID; it remains the same challenge.
            retried = await client.post(
                f"{resource}/attempts",
                headers=owner,
                json={
                    **data,
                    "event": str(uuid4()),
                    "revision": response.json()["progress"]["revision"],
                },
            )
            assert retried.status_code == 200, retried.text
            assert (await client.get(endpoint, headers=owner)).json()[
                "independent_observations"
            ] == 2

            # A guided T15 assessment on the same skill cannot change mastery.
            next_url = f"{base}/micro/skills/DA-01/next"
            offered = await client.post(next_url, headers=owner, json={"practice": True})
            assert offered.status_code == 200, offered.text
            guided = offered.json()
            assert guided["challenge"]["mode"] == "guided"
            with Session(engine) as db:
                guide_answers = db.get(MicroAssignment, UUID(guided["id"])).scoring[
                    "answer"
                ]
            practice = await client.post(
                f"{base}/micro/assignments/{guided['id']}/attempts",
                headers=owner,
                json={"event": str(uuid4()), "answers": guide_answers},
            )
            assert practice.status_code == 200, practice.text
            assert practice.json()["evidence_kind"] == "guided"
            assert practice.json()["independent_observations"] == 2
            assert practice.json()["mastery_probability"] == updated["mastery_probability"]

            offered = await client.post(
                next_url, headers=owner, json={"after": guided["id"]}
            )
            assert offered.status_code == 200, offered.text
            fresh = offered.json()
            with Session(engine) as db:
                answers = db.get(MicroAssignment, UUID(fresh["id"])).scoring["answer"]
            attempts_url = f"{base}/micro/assignments/{fresh['id']}/attempts"
            delivery = {"event": str(uuid4()), "answers": answers}
            scored = await client.post(attempts_url, headers=owner, json=delivery)
            assert scored.status_code == 200, scored.text
            assert scored.json()["independent_observations"] == 3
            assert scored.json()["mastery_probability"] > updated["mastery_probability"]
            assert (
                await client.post(attempts_url, headers=owner, json=delivery)
            ).json() == scored.json()
            second = await client.post(
                attempts_url, headers=owner, json={**delivery, "event": str(uuid4())}
            )
            assert second.json()["independent_observations"] == 3
            combined = (await client.get(endpoint, headers=owner)).json()
            assert combined["independent_observations"] == 3
            assert combined["mastery_probability"] == scored.json()["mastery_probability"]
            assert not combined["recommendation"]["curriculum_unlock_granted"]

            for username in ("other-student", "other-class"):
                signed = await client.post(
                    path(alpha, "auth/session"),
                    json={
                        "role": "student",
                        "username": username,
                        "password": password,
                    },
                )
                assert signed.status_code == 200, signed.text
                headers = authorization(signed.json()["session_token"])
                cold = await client.get(endpoint, headers=headers)
                assert cold.status_code == 200, cold.text
                assert cold.json()["independent_observations"] == 0
            teacher = authorization(
                (await sign_in(client, alpha, "teacher"))["session_token"]
            )
            problem(await client.get(endpoint, headers=teacher), 403, "ACCESS_DENIED")
            problem(
                await client.get(
                    path(beta, "learning/adaptive/skills/DA-01"), headers=owner
                ),
                401,
                "INVALID_SESSION",
            )
            problem(
                await client.get(f"{base}/adaptive/skills/fake", headers=owner),
                404,
                "SKILL_NOT_AVAILABLE",
            )
            assert (
                await client.get(endpoint + "?interest=fake", headers=owner)
            ).status_code == 422

    asyncio.run(scenario())
