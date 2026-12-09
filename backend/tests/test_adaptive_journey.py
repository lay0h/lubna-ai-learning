"""Verify lesson adaptation, cross-source novelty and two synthetic paths."""

import asyncio
import json
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.api.adaptive import T15_SKILLS, estimate_skill
from app.database.learning import ActivityAttempt, LessonProgress
from app.database.micro_challenges import MicroAssignment
from app.database.models import ClassroomMembership
from app.services.adaptive_learning import DifficultyBounds, LearningEvidence, estimate, recommend
from app.services.adaptive_support import support_for
from app.services.balance_missions import select_mission
from app.services.micro_challenges import Blueprint, CONTENT, grade, render
from app.services.t03_evidence import EvidenceSnapshot, LearningEvent
from app.services.t03_skill_catalog import ACTIVITY_BY_VERSION
from app.services.t13_journey import LESSONS, mapped_event
from test_access_api import authorization, client_for, database, path, problem, sign_in  # noqa: F401

STAMP = datetime(2026, 12, 9, tzinfo=UTC)


def lesson_event(lesson_id, objective, *, item="example", correct=True, subskill=None):
    version = LESSONS[lesson_id].version
    mapping = next(
        activity for activity in ACTIVITY_BY_VERSION.values()
        if activity.lesson_id == lesson_id and activity.curriculum_version == version
    )
    return LearningEvent(
        event_id=f"lesson:{lesson_id}:{item}", membership_id="learner",
        lab_id=mapping.lab_id, lesson_id=lesson_id, activity_id=mapping.activity_id,
        curriculum_version=version, question_version=version, challenge_id=f"{lesson_id}:{item}",
        objective_id=objective, objective_ids=(objective,), skill_id=mapping.skill_for(objective),
        subskill_id=subskill, rubric_version=mapping.scoring_version, difficulty=None,
        activity_type="independent-assessment", evidence_kind="independent", attempt_index=1,
        correct=correct, hints_used=0, assistance=(), timestamp=STAMP,
        response_duration_ms=None, part=None, run=1,
    )


def snapshot(*events):
    return EvidenceSnapshot(
        membership_id="learner", events=events, progress=(), hints=(),
        exposed_challenge_ids=tuple(event.challenge_id for event in events), unmapped_event_count=0,
    )


def test_mapped_lesson_evidence_covers_all_worlds_and_preserves_formative_practice():
    for lesson_id, source in LESSONS.items():
        mapping = next(
            entry for entry in ACTIVITY_BY_VERSION.values()
            if entry.lesson_id == lesson_id and entry.curriculum_version == source.version
        )
        assert set(source.objectives) <= set(mapping.objectives)
    inputs = (
        ("ai-around-me", "DA-01", "DA-01"),
        ("how-ai-sees", "VI-02", "VI-02"),
        ("context", "meaning", "t13-word-context"),
        ("t11v2-science", "AD-V2-CLAIM-JUDGMENT", "t13-claim-status"),
        ("add-context", "PL-V2-CONTEXT", "t13-prompt-context"),
    )
    for lesson_id, objective, skill_id in inputs:
        event = lesson_event(lesson_id, objective)
        assert mapped_event(event).skill_id == skill_id
        state = estimate_skill("learner", T15_SKILLS[skill_id], snapshot(event), [])
        assert state.independent_count == (0 if lesson_id == "add-context" else 1)
        assert mapped_event(event.model_copy(update={"correct": None})) is None
        assert mapped_event(event.model_copy(update={"curriculum_version": "unreviewed"})) is None


def test_same_fact_in_lesson_and_challenge_counts_once_even_after_an_exposure():
    event = lesson_event("vi-vision-mission", "t13-class-balance", item="06-cups")
    source = mapped_event(event)
    fingerprint = source.challenge_id.removeprefix("t15:")
    assessment = replace(source, event_id="assessment", timestamp=STAMP + timedelta(seconds=1))
    skill = T15_SKILLS[source.skill_id]
    state = estimate_skill("learner", skill, snapshot(event), [assessment])
    assert state.independent_count == 1
    assert state.independent == (source,)
    exposed = estimate_skill(
        "learner", skill, snapshot(event), [],
        served=[(fingerprint, STAMP - timedelta(seconds=1))],
    )
    assert exposed.independent_count == 0


def test_synthetic_histories_take_different_routes_through_real_policy():
    fixture = json.loads((Path(__file__).parent / "fixtures/adaptive_class_balance_histories.json").read_text())
    skill = fixture["skill_id"]
    bounds = DifficultyBounds(**fixture["classroom_bounds"])
    for learner in fixture["learners"]:
        events, seen = [], set()
        state = estimate(learner["id"], skill, [])
        action = recommend(state, bounds)
        for step, spec in enumerate(learner["events"]):
            assert action.difficulty == spec["difficulty"]
            public, private, _ = select_mission(action.difficulty, seen, spec["kind"])
            assert public["fingerprint"] not in seen
            seen.add(public["fingerprint"])
            answer = dict(private["answer"])
            if not spec["correct"]:
                answer = {
                    part["id"]: next(option["id"] for option in part["options"]
                                     if option["id"] != private["answer"][part["id"]])
                    for part in public["parts"]
                }
            _, score, maximum = grade(public, private, answer)
            events.append(LearningEvidence(
                event_id=f"attempt-{step}", membership_id=learner["id"], lab_id=public["lab_id"],
                activity_id=public["template_id"], challenge_id=public["fingerprint"],
                skill_id=skill, objective_id=public["objective_id"], rubric_version=public["rubric_version"],
                difficulty=action.difficulty, attempt_index=1, correct=score == maximum,
                hints_used=spec["hints"], timestamp=STAMP + timedelta(seconds=step),
                evidence_kind=spec["kind"], support_key=spec.get("support_key"),
            ))
            prior_mastery = state.mastery
            state = estimate(learner["id"], skill, events)
            if spec["kind"] == "guided":
                assert state.mastery == prior_mastery
            action = recommend(state, bounds)
            assert action.action == learner["expected_actions"][step]
            assert action.difficulty == learner["expected_difficulties"][step]
            assert state.independent_count == learner["expected_observations"][step]
            if action.action in {"alternative_explanation", "guided_practice"}:
                assert support_for(state)
        assert not {"answer", "scoring", "hint"} & public.keys()


def test_each_skill_has_fresh_inventory_after_four_level_advancing_attempts():
    for skill_id, bank in CONTENT.items():
        assert len({case["id"] for case in bank}) >= 6
        for case in (case for case in bank if case["id"].startswith("journey-")):
            for difficulty in range(1, 4):
                blueprint = Blueprint(skill_id, T15_SKILLS[skill_id]["labId"], "independent", difficulty)
                public, private, _ = render(blueprint, case, "mystery")
                assert grade(public, private, private["answer"])[1:] == (difficulty, difficulty)


def test_integrated_world_gate_protects_direct_supplemental_reads_and_writes(database):  # noqa: F811
    settings, engine, school, _, _ = database
    micro = path(school, "learning/micro")
    skill = f"{micro}/skills/VI-02"

    async def exercise():
        async with client_for(settings) as legacy:
            student = authorization((await sign_in(legacy, school, "student"))["session_token"])
            assignment = await legacy.post(f"{skill}/next", headers=student, json={"practice": True})
            assert assignment.status_code == 200
            assignment_id = assignment.json()["id"]
            with Session(engine) as db:
                answer = db.get(MicroAssignment, UUID(assignment_id)).scoring["answer"]

        integrated = settings.model_copy(update={"discovery_student_flow": True})
        async with client_for(integrated, base_url="http://127.0.0.1") as client:
            student = authorization((await sign_in(client, school, "student"))["session_token"])
            for endpoint in (f"{skill}/current", path(school, "learning/adaptive/skills/VI-02")):
                problem(await client.get(endpoint, headers=student), 403, "WORLD_PREREQUISITES_REQUIRED")
            for endpoint, body in (
                (f"{skill}/next", {}),
                (f"{micro}/assignments/{assignment_id}/attempts", {"answers": answer}),
                (f"{micro}/assignments/{assignment_id}/hints", {}),
                (f"{micro}/assignments/{assignment_id}/reflection", {"text": "أراجع إجابتي"}),
            ):
                response = await client.post(endpoint, headers=student, json={"event": str(uuid4()), **body}
                                             if "/assignments/" in endpoint else body)
                problem(response, 403, "WORLD_PREREQUISITES_REQUIRED")

    asyncio.run(exercise())


def test_lesson_context_requires_scoped_completion_and_serves_targeted_followup(database):  # noqa: F811
    settings, engine, school, other, _ = database

    async def exercise():
        async with client_for(settings) as client:
            signed_in = await sign_in(client, school, "student")
            headers = authorization(signed_in["session_token"])
            suggestion = path(school, "learning/adaptive/lessons/ai-around-me")
            challenge = path(school, "learning/micro/skills/DA-01/next")
            assert (await client.get(suggestion, headers=headers)).json() == {"recommendation": None}
            rejected = await client.post(challenge, json={"lesson_id": "ai-around-me"}, headers=headers)
            problem(rejected, 404, "ADAPTIVE_CONTEXT_UNAVAILABLE")
            with Session(engine) as db, db.begin():
                member = db.get(ClassroomMembership, UUID(signed_in["membership_id"]))
                row = LessonProgress(
                    school_id=member.school_id, classroom_id=member.classroom_id,
                    membership_id=member.id, lesson="ai-around-me",
                    release="1.0.0", revision=1, scene="complete", completed=True,
                )
                db.add(row)
                db.flush()
                db.add(ActivityAttempt(
                    progress_id=row.id, school_id=row.school_id, event_id=uuid4(),
                    activity="discover-ai.ai-around-me", item="fixture-rule",
                    response={
                        "schemaVersion": 2, "curriculumVersion": "1.1.0-draft.da01.visual.1",
                        "objectiveId": "DA-01", "subskillId": "programming",
                        "activityType": "independent-assessment", "independent": True, "attemptNumber": 1,
                    },
                    correct=False,
                ))
            response = await client.get(suggestion, headers=headers)
            assert response.json()["recommendation"]["action"] == "alternative_explanation"
            assigned = await client.post(challenge, json={"lesson_id": "ai-around-me"}, headers=headers)
            assert assigned.status_code == 200, assigned.text
            assert assigned.json()["challenge"]["mode"] == "guided"
            assert "القاعدة نفسها" in assigned.json()["instruction"]["explanation"]
            assert (await client.post(challenge, json={"lesson_id": "ai-around-me"}, headers=headers)).json() == assigned.json()
            assignment_id = assigned.json()["id"]
            with Session(engine) as db:
                answer = db.get(MicroAssignment, UUID(assignment_id)).scoring["answer"]
            scored = await client.post(
                path(school, f"learning/micro/assignments/{assignment_id}/attempts"), headers=headers,
                json={"event": str(uuid4()), "answers": answer},
            )
            assert scored.json()["evidence_kind"] == "guided"
            assert scored.json()["independent_observations"] == 1
            reassessment = await client.post(
                challenge, headers=headers, json={"lesson_id": "ai-around-me", "after": assignment_id},
            )
            assert reassessment.json()["challenge"]["mode"] == "followup"
            assert reassessment.json()["challenge"]["instructions"] != assigned.json()["challenge"]["instructions"]
            other_student = await sign_in(client, other, "student")
            own_suggestion = path(other, "learning/adaptive/lessons/ai-around-me")
            other_headers = authorization(other_student["session_token"])
            assert (await client.get(own_suggestion, headers=other_headers)).json() == {"recommendation": None}

    asyncio.run(exercise())
