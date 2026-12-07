import asyncio
import json
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

from app.api import (
    detective_v2,
    discovery_student,
    language_context,
    language_final,
    language_lab,
    language_library,
    language_prediction,
    prompt_lab_v2,
)
from app.api.learning import block_reason, principal, release
from app.database.connection import create_session_factory
from app.database.learning import ActivityAttempt, ActivityHint, LessonProgress
from app.database.models import Account, ClassroomMembership, School
from app.services.access_errors import AccessError
from app.services.passwords import hash_password
from app.services.t03_evidence import EvidenceSnapshot, read_student_evidence
from app.services.t03_recommendations import (
    RecommendationResult,
    recommendation_for_student,
)
from app.services.t03_skill_catalog import ACTIVITIES

FIXTURE = Path(__file__).parent / "fixtures/t03_t13_synthetic.json"


def test_catalog_covers_live_skill_producers():
    entries = {(x.lesson_id, x.curriculum_version): x for x in ACTIVITIES}
    assert len(entries) == len(ACTIVITIES)
    for key, lesson in release()["lessons"].items():
        entry = entries[key, "1.0.0"]
        assert entry.activity_id == lesson["activity"]
        assert entry.objectives == (lesson["objectiveId"],)
    for key, objective in discovery_student.OBJECTIVES.items():
        plan = discovery_student.assignment(key, [], [], 1, datetime.now(UTC))
        assert entries[key, plan["version"]].objectives == (objective,)
    vi = release("1.1.0")["lessons"]["how-ai-sees"]
    assert entries["how-ai-sees", "1.1.0"].objectives == tuple(
        o["id"] for o in vi["vi"]["objectives"]
    )

    specs = (
        (language_lab, "ll01-language", "objective_id"),
        (language_library, "ll02-library", "objective"),
        (language_context, "ll03-context", "objective"),
        (language_prediction, language_prediction.ACTIVITY, "objective"),
        (language_final, language_final.ACTIVITY, "strand"),
    )
    for module, activity, field in specs:
        bank = module.load("server-review/question_bank.draft.json")
        if module is language_lab:
            authored = module.load("content/objectives.json")
            assert {item["id"] for item in authored} == set(
                entries[module.LESSON, module.VERSION].objectives
            )
            bank = bank["assessment"]
        entry = entries[module.LESSON, module.VERSION]
        assert entry.activity_id == activity
        assert {item[field] for item in bank} <= set(entry.objectives)
    for station in detective_v2.content()["mapping"]["stations"]:
        assert entries[station["lessonId"], detective_v2.VERSION].objectives == tuple(
            station["objectiveIds"]
        )
    for lesson, objectives in prompt_lab_v2.OBJECTIVES.items():
        entry = entries[lesson, prompt_lab_v2.VERSION]
        assert (
            entry.activity_id
            == prompt_lab_v2.content()["station"][lesson]["activity_id"]
        )
        assert entry.objectives == tuple(objectives)


def test_independent_fixture_can_be_loaded_without_postgres():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    snapshots = [EvidenceSnapshot.model_validate(data) for data in fixture["snapshots"]]
    result = RecommendationResult.model_validate(fixture["recommendation"])
    assert {event.lab_id for event in snapshots[0].events} == {
        "discover_ai",
        "visual_intelligence",
        "language_lab",
        "ai_detective",
        "prompt_lab",
    }
    eligible, assisted, *draft = snapshots[0].events
    assert eligible.t13_v1()["schema_version"] == 1
    assert assisted.t13_v1()["evidence_kind"] == "formative"
    assert all(event.t13_v1() is None for event in draft)
    assert not snapshots[1].events
    assert not result.recommendation.curriculum_unlock_granted
    inputs = fixture["estimator_inputs"]
    assert set(inputs[0]) == set(eligible.t13_v1())
    assert {event["lab_id"] for event in inputs} == {
        event.lab_id for event in snapshots[0].events
    }
    assert all(event["difficulty"] in (1, 2, 3) for event in inputs)


def test_private_handoff_reads_persisted_history_and_honors_scope(database):  # noqa: F811
    settings, engine, alpha, beta, _ = database
    classmate_password = "Synthetic classmate passphrase"
    now = datetime.now(UTC)
    with Session(engine) as db, db.begin():
        school = db.scalar(select(School).where(School.slug == alpha.slug))
        for username, room in zip(
            ("classmate", "another-class"), alpha.classroom_ids, strict=True
        ):
            account = Account(
                school_id=school.id,
                username=username,
                username_key=username,
                role="student",
                display_name=username,
                password_hash=hash_password(classmate_password),
            )
            db.add(account)
            db.flush()
            db.add(
                ClassroomMembership(
                    school_id=school.id,
                    classroom_id=room,
                    account_id=account.id,
                    role="student",
                )
            )

    async def submit():
        async with client_for(settings) as client:
            signed = await sign_in(client, alpha, "student")
            other = await sign_in(client, beta, "student")
            teacher = await sign_in(client, alpha, "teacher")
            tokens = []
            for username in ("classmate", "another-class"):
                result = await client.post(
                    path(alpha, "auth/session"),
                    json={
                        "role": "student",
                        "username": username,
                        "password": classmate_password,
                    },
                )
                assert result.status_code == 200
                tokens.append(result.json()["session_token"])
            headers = authorization(signed["session_token"])
            base = path(alpha, "learning")
            response = await client.post(
                f"{base}/lessons/ai-around-me/start", headers=headers
            )
            assert response.status_code == 200
            progress_id = response.json()["id"]
            resource = f"{base}/progress/{progress_id}"
            response = await client.patch(
                f"{resource}/checkpoint",
                headers=headers,
                json={
                    "scene": "practice",
                    "revision": 1,
                },
            )
            assert response.status_code == 200
            attempt = {
                "event": str(uuid4()),
                "revision": 2,
                "item": "voice-assistant",
                "answer": "not-ai",
            }
            first = await client.post(
                f"{resource}/attempts", headers=headers, json=attempt
            )
            assert first.status_code == 200 and first.json()["correct"] is False
            hint = await client.post(
                f"{resource}/hints",
                headers=headers,
                json={
                    "event": str(uuid4()),
                    "revision": 3,
                    "item": "voice-assistant",
                },
            )
            assert hint.status_code == 200
            retry = {**attempt, "event": str(uuid4()), "revision": 4, "answer": "ai"}
            accepted = await client.post(
                f"{resource}/attempts", headers=headers, json=retry
            )
            replay = await client.post(
                f"{resource}/attempts", headers=headers, json=retry
            )
            assert accepted.status_code == replay.status_code == 200
            assert accepted.json() == replay.json()
            baseline = await client.get(f"{resource}/result", headers=headers)
            assert baseline.status_code == 200 and len(baseline.json()["attempts"]) == 2
            problem(
                await client.get(
                    f"{resource}/result", headers=authorization(tokens[0])
                ),
                404,
                "PROGRESS_NOT_FOUND",
            )
            return signed, other, teacher, tokens, progress_id

    student, other, teacher, tokens, progress_id = asyncio.run(submit())
    factory = create_session_factory(engine)
    with factory() as db, db.begin():
        db.info["school_slug"] = alpha.slug
        owner = principal(db, alpha.slug, student["session_token"])
        member = owner.membership
        # Synthetic records use the exact persistence shape of the lesson writers.
        samples = (
            (
                "how-ai-sees",
                "1.1.0",
                release("1.1.0")["lessons"]["how-ai-sees"]["activity"],
                "mix-yellow",
                {"objectiveId": "VI-02", "activityType": "practice"},
                True,
            ),
            (
                "human-vs-ai",
                "1.0.0",
                "discover-ai.human-vs-ai",
                "da02-v-assess-cat",
                {
                    "curriculumVersion": "1.1.0-draft.da02.visual.1",
                    "objectiveId": "DA-02",
                    "questionVersion": "1.1.0-draft.da02.visual.1",
                    "activityType": "independent-assessment",
                    "part": "action",
                    "independent": True,
                    "assignedItems": ["da02-v-assess-comfort"],
                },
                True,
            ),
            (
                "context",
                language_context.VERSION,
                "ll03-context",
                "context-fixture",
                {
                    "objectiveId": "meaning",
                    "activityType": "independent-assessment",
                    "independent": True,
                    "responseDurationMs": 1000,
                },
                False,
            ),
            (
                "t11v2-science",
                detective_v2.VERSION,
                detective_v2.ACTIVITY,
                "science-fixture",
                {
                    "objectiveIds": [
                        "AD-V2-CLAIM-JUDGMENT",
                        "AD-V2-EVIDENCE-SUFFICIENCY",
                    ],
                    "activityType": "independent-assessment",
                    "independent": True,
                },
                True,
            ),
            (
                "refine-compare",
                prompt_lab_v2.VERSION,
                "prompt-lab.refine-compare",
                "prompt-fixture",
                {"activityType": "independent_assessment", "independent": True},
                None,
            ),
        )
        for lesson, version, activity, item, response, grade in samples:
            row = LessonProgress(
                school_id=member.school_id,
                classroom_id=member.classroom_id,
                membership_id=member.id,
                lesson=lesson,
                release=version,
                scene="fixture",
                revision=1,
                completed=False,
            )
            db.add(row)
            db.flush()
            db.add(
                ActivityAttempt(
                    progress_id=row.id,
                    school_id=row.school_id,
                    event_id=uuid4(),
                    item=item,
                    activity=activity,
                    correct=grade,
                    created_at=now,
                    response={
                        **response,
                        "answer": "protected-fixture",
                        "target": ["never exported"],
                    },
                )
            )
            if lesson == "refine-compare":
                db.add(
                    ActivityHint(
                        progress_id=row.id,
                        school_id=row.school_id,
                        event_id=uuid4(),
                        item=f"{activity}:{item}",
                        hint_index=0,
                        created_at=now - timedelta(seconds=1),
                    )
                )

        db.flush()
        # The restricted role runs the exact projection SQL under T03 RLS.
        connection = db.connection()
        connection.exec_driver_sql(
            "CREATE ROLE t03_handoff_read_test NOLOGIN NOBYPASSRLS"
        )
        connection.exec_driver_sql(
            "GRANT USAGE ON SCHEMA lubna TO t03_handoff_read_test"
        )
        connection.exec_driver_sql(
            "GRANT SELECT ON lubna.schools, lubna.lesson_progress, "
            "lubna.activity_attempts, lubna.activity_hints TO t03_handoff_read_test"
        )
        connection.exec_driver_sql("SET LOCAL ROLE t03_handoff_read_test")
        snapshot = read_student_evidence(db, owner)
        assert len(snapshot.events) == 7
        assert len(snapshot.hints) == 2
        assert len(snapshot.progress) == 6
        assert snapshot.membership_id == student["membership_id"]
        assert "protected-fixture" not in snapshot.model_dump_json()
        assert "never exported" not in snapshot.model_dump_json()
        assert "human-vs-ai:da02-v-assess-comfort" in snapshot.exposed_challenge_ids
        events = [
            event for event in snapshot.events if event.lesson_id == "ai-around-me"
        ]
        assert [
            (e.attempt_index, e.hints_used, e.correct, e.evidence_kind) for e in events
        ] == [
            (1, 0, False, "independent"),
            (2, 1, True, "formative"),
        ]
        assert events[0].event_id.startswith(f"t03:{UUID(progress_id)}:")
        rgb = next(e for e in snapshot.events if e.lab_id == "visual_intelligence")
        assert rgb.evidence_kind == "formative" and rgb.t13_v1()["skill_id"] == "VI-02"
        assert all(
            e.t13_v1() is None
            for e in snapshot.events
            if e.lesson_id not in {"ai-around-me", "how-ai-sees"}
        )
        language = next(e for e in snapshot.events if e.lab_id == "language_lab")
        assert (language.skill_id, language.response_duration_ms) == (
            "t13-word-context",
            1000,
        )
        prompt = next(e for e in snapshot.events if e.lab_id == "prompt_lab")
        assert prompt.evidence_kind == "ungraded" and prompt.hints_used == 1

        prototype = json.loads(FIXTURE.read_text(encoding="utf-8"))["recommendation"]

        def provider(context):
            assert list(context.events) == events
            assert context.excluded_challenge_ids == ("ai-around-me:voice-assistant",)
            return prototype

        arguments = {
            "skill_id": "DA-01",
            "minimum": 1,
            "maximum": 1,
            "provider": provider,
        }
        selected = recommendation_for_student(
            db,
            owner,
            **arguments,
            allowed_items={"light-switch": "ai-around-me:light-switch"},
        )
        assert selected.next_item_id == "light-switch"
        assert recommendation_for_student(db, owner, **arguments).next_item_id is None
        assert (
            recommendation_for_student(
                db,
                owner,
                **{
                    **arguments,
                    "provider": lambda _: {
                        **prototype,
                        "recommendation": {
                            **prototype["recommendation"],
                            "difficulty": 2,
                        },
                    },
                },
            )
            is None
        )
        assert (
            recommendation_for_student(
                db,
                owner,
                **{
                    **arguments,
                    "provider": lambda _: {
                        **prototype,
                        "recommendation": {
                            **prototype["recommendation"],
                            "curriculum_unlock_granted": True,
                        },
                    },
                },
            )
            is None
        )
        assert (
            block_reason({"approval": "major-transition"}, {})
            == "TEACHER_APPROVAL_REQUIRED"
        )
        assert read_student_evidence(db, owner) == snapshot
        connection.exec_driver_sql(
            "SELECT set_config('lubna.school_slug', %s, true)", (beta.slug,)
        )
        assert not read_student_evidence(db, owner).events
        db.info["full_journey_preview"] = True
        with pytest.raises(AccessError, match="PREVIEW_UNAVAILABLE"):
            read_student_evidence(db, owner)
        db.rollback()

    for school, token in [
        (alpha, tokens[0]),
        (alpha, tokens[1]),
        (beta, other["session_token"]),
    ]:
        with factory() as db, db.begin():
            db.info["school_slug"] = school.slug
            stranger = principal(db, school.slug, token)
            assert not read_student_evidence(db, stranger).events
    with factory() as db, db.begin():
        db.info["school_slug"] = alpha.slug
        from app.services.access import authenticate

        teacher_principal = authenticate(db, alpha.slug, teacher["session_token"], now)
        with pytest.raises(AccessError) as error:
            read_student_evidence(db, teacher_principal)
        assert error.value.status == 403


def test_unmapped_content_fails_closed():
    from app.services.t03_evidence import _project

    moment = datetime.now(UTC)
    identity = {key: uuid4() for key in ("id", "event_id")}
    row = SimpleNamespace(
        **identity,
        release="unregistered",
        activity="unknown",
        lesson="ai-around-me",
        scene="practice",
        revision=2,
        completed=False,
        updated_at=moment,
        is_hint=False,
        response={"schemaVersion": 99},
        correct=True,
    )
    projected = _project([row], "synthetic")
    assert projected.unmapped_event_count == 1
    assert not projected.events
    assert projected.progress[0].revision == 2
