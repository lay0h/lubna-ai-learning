import asyncio
import base64
import os
import secrets
from threading import Event
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from test_access_api import authorization, client_for, problem
from test_cv_dataset import _registry

from app.config import TEAM_TESTING_SCHOOL_SLUG, Settings
from app.database.connection import verify_team_testing_runtime
from app.database.cv_training import CVTrainingRun
from app.database.learning import ActivityAttempt
from app.database.models import (
    Account,
    Classroom,
    ClassroomMembership,
    School,
    StudentProfile,
)
from app.services.cv_model import CVTrainingCancelled
from app.services.passwords import hash_password
from scripts.grant_local_vision_preview_runtime import grant_runtime


@pytest.fixture
def preview_database(request, monkeypatch):
    if not (raw_owner := os.getenv("LUBNA_TEST_DATABASE_URL")):
        pytest.skip(
            "Configure a local disposable PostgreSQL instance for integration tests."
        )
    owner = make_url(raw_owner)
    runtime = make_url(os.environ["LUBNA_DATABASE_URL"])
    assert (owner.database or "").startswith("lubna_test_")
    assert owner.host == runtime.host and owner.host in ("127.0.0.1", "::1")
    assert owner.port == runtime.port and not owner.query and not runtime.query
    assert owner.username != runtime.username
    team = getattr(request, "param", None) == "team"
    name = f"lubna_preview_{'team' if team else 'test'}_cv_{uuid4().hex[:12]}"
    admin = create_engine(
        owner.set(database="postgres"),
        isolation_level="AUTOCOMMIT",
        hide_parameters=True,
    )
    with admin.connect() as db:
        db.exec_driver_sql(f"CREATE DATABASE {name}")
    owner = owner.set(database=name)
    runtime = runtime.set(database=name)
    monkeypatch.setenv(
        "LUBNA_DATABASE_URL", runtime.render_as_string(hide_password=False)
    )
    monkeypatch.setenv(
        "LUBNA_MIGRATION_DATABASE_URL", owner.render_as_string(hide_password=False)
    )
    engine = create_engine(owner, hide_parameters=True)
    try:
        command.upgrade(Config("alembic.ini"), "head")
        grant_runtime(engine, runtime)
        credentials = {}
        with Session(engine) as db, db.begin():
            school = School(
                slug=TEAM_TESTING_SCHOOL_SLUG if team else "synthetic-preview",
                display_name="Synthetic CV", preview_only=not team,
            )
            db.add(school)
            db.flush()
            for username in ("first-learner", "adult-research" if team else "second-learner"):
                password = secrets.token_urlsafe(21)
                account = Account(
                    school_id=school.id,
                    username=username,
                    username_key=username,
                    role="student",
                    display_name=username,
                    password_hash=hash_password(password),
                )
                room = Classroom(school_id=school.id, display_name=username)
                db.add_all([account, room])
                db.flush()
                db.add_all(
                    [
                        StudentProfile(school_id=school.id, student_id=account.id),
                        ClassroomMembership(
                            school_id=school.id,
                            classroom_id=room.id,
                            account_id=account.id,
                            role="student",
                        ),
                    ]
                )
                credentials[username] = password
        yield engine, runtime, credentials
    finally:
        engine.dispose()
        with admin.connect() as db:
            db.exec_driver_sql(f"DROP DATABASE {name}")
        admin.dispose()


def test_vision_preview_pipeline_and_mission(preview_database, tmp_path, monkeypatch):
    engine, runtime, accounts = preview_database
    dataset_root = tmp_path / "dataset"
    # A uniform synthetic 4 × 4 JPEG exercises the image response contract.
    jpeg = (
        "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nI"
        "CIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMj"
        "IyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAAEAAQDASIAAhEBAxEB/8QAFQABAQAAAAAAAAA"
        "AAAAAAAAAAAf/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/8QAFQEBAQAAAAAAAAAAAAAAAAAAAwT/xAAUEQEAAAAA"
        "AAAAAAAAAAAAAAAA/9oADAMBAAIRAxEAPwCJALgP/9k="
    )
    registry, chosen, rows = _registry(
        dataset_root, monkeypatch, image=base64.b64decode(jpeg)
    )
    error_asset = next(row["asset_id"] for row in rows if row["split"] == "test")
    settings = Settings(
        database_url=runtime.render_as_string(hide_password=False),
        t01_secret_key=secrets.token_urlsafe(36),
        full_journey_preview=True,
        vision_student_flow=True,
        cv_student_enabled=True,
        cv_internal_preview_enabled=True,
        vision_mission_preview=True,
        cv_dataset_root=dataset_root,
        cv_model_dir=tmp_path / "models",
        _env_file=None,
    )
    cancellation = Event()

    def test_worker(*, run_id, selection, cancel_event, report, **_kwargs):
        report("evaluating_held_out_test", 90)
        # Test the worker/API lifecycle separately from the private dataset and TensorFlow runtime.
        if cancellation.is_set():
            assert cancel_event.wait(8)
            raise CVTrainingCancelled()
        return {
            "model_id": f"fixture-{run_id}",
            "model_sha256": "a" * 64,
            "artifact_path": "private-test-path",
            "model_config": {"backbone": "fixture"},
            "preprocessing": {"image_size": [224, 224]},
            "test_evaluated": True,
            "test_split_sha256": selection.split_hashes["test"],
            "training_class_counts": selection.training_class_counts,
            "metrics": {"test": {"accuracy": 0.5, "macro_f1": 0.5}},
            "predictions": [
                {
                    "asset_id": error_asset,
                    "actual_label": "cat",
                    "predicted_label": "dog",
                    "correct": False,
                },
            ],
        }

    monkeypatch.setattr("app.services.cv_runs.train_cv_model", test_worker)
    prefix = "/v1/schools/synthetic-preview/"

    async def scenario():
        async with client_for(settings, base_url="http://127.0.0.1:8007") as client:

            async def login(username):
                response = await client.post(
                    prefix + "auth/session",
                    json={
                        "username": username,
                        "password": accounts[username],
                        "role": "student",
                    },
                )
                assert response.status_code == 200, response.text
                return authorization(response.json()["session_token"])

            headers = await login("first-learner")
            foreign = await login("second-learner")
            problem(await client.get(prefix + "cv/status"), 401, "INVALID_SESSION")
            world = (
                await client.get(prefix + "learning/worlds", headers=headers)
            ).json()["worlds"][1]
            assert "vi-vision-mission" in {
                node["id"] for node in world["lessons"] if node["playable"]
            }
            catalog = (
                await client.get(prefix + "cv/catalog/animals", headers=headers)
            ).json()
            exposed = {
                item["asset_id"]
                for group in catalog["classes"]
                for item in group["assets"]
            }
            assert exposed == set(chosen)
            test_id = next(row["asset_id"] for row in rows if row["split"] == "test")
            sample = await client.get(
                prefix + f"cv/assets/{chosen[0]}/preview", headers=headers
            )
            assert sample.status_code == 200 and sample.json()["base64"] == jpeg
            problem(
                await client.get(
                    prefix + f"cv/assets/{test_id}/preview", headers=headers
                ),
                404,
                "CV_PREVIEW_UNAVAILABLE",
            )

            async def run(mode, images, event=None):
                return await client.post(
                    prefix + "cv/runs",
                    headers=headers,
                    json={
                        "dataset_id": catalog["dataset_id"],
                        "dataset_version": catalog["dataset_version"],
                        "manifest_sha256": registry.manifest_sha256,
                        "category_id": "animals",
                        "selected_asset_ids": images,
                        "selection_mode": mode,
                        "operation_id": str(event or uuid4()),
                    },
                )

            async def wait(run_id, expected):
                for _ in range(80):
                    reply = await client.get(
                        prefix + f"cv/runs/{run_id}", headers=headers
                    )
                    assert reply.status_code == 200
                    if reply.json()["status"] == expected:
                        return reply.json()
                    await asyncio.sleep(0.05)
                pytest.fail(f"Worker did not reach {expected}")

            problem(
                await run("balanced", [test_id, *chosen[1:]]), 409, "CV_DATASET_INVALID"
            )
            event = uuid4()
            base = await run("balanced", chosen, event)
            assert base.status_code == 202, base.text
            run_id = base.json()["run_id"]
            assert (await run("balanced", chosen, event)).json()["run_id"] == run_id
            problem(
                await client.get(prefix + f"cv/runs/{run_id}", headers=foreign),
                404,
                "CV_RUN_NOT_FOUND",
            )
            first = await wait(run_id, "completed")
            alt = await run("class_balance_experiment", chosen[:-2])
            assert alt.status_code == 202, alt.text
            second = await wait(alt.json()["run_id"], "completed")
            assert first["split_hashes"]["test"] == second["split_hashes"]["test"]
            assert (
                first["split_hashes"]["validation"]
                == second["split_hashes"]["validation"]
            )
            result = await client.get(
                prefix + f"cv/runs/{run_id}/result", headers=headers
            )
            assert "private-test-path" not in result.text
            error_preview = prefix + f"cv/runs/{run_id}/errors/{error_asset}/preview"
            assert (await client.get(error_preview, headers=headers)).json()[
                "base64"
            ] == jpeg
            problem(
                await client.get(error_preview, headers=foreign),
                404,
                "CV_RUN_NOT_FOUND",
            )
            pair_payload = {
                "v1_run_id": run_id,
                "v2_run_id": second["run_id"],
                "change_type": "class_balance",
                "rationale": "Change counts for the test.",
            }
            pair = await client.post(
                prefix + "cv/comparisons", headers=headers, json=pair_payload
            )
            assert pair.status_code == 201 and pair.json()["comparable"], pair.text
            same_pair = await client.post(
                prefix + "cv/comparisons", headers=headers, json=pair_payload
            )
            assert same_pair.json()["comparison_id"] == pair.json()["comparison_id"]
            problem(
                await client.post(
                    prefix + "cv/comparisons", headers=foreign, json=pair_payload
                ),
                404,
                "CV_RUN_NOT_FOUND",
            )

            async def station(lesson, proof):
                opened = await client.post(
                    prefix + f"learning/lessons/{lesson}/start", headers=headers
                )
                assert opened.status_code == 200, opened.text
                state = opened.json()
                assert not {"answer", "hint", "explanation"}.intersection(
                    state["lesson"]["items"][0]
                )
                route = prefix + f"learning/progress/{state['id']}"
                for step in ["experiment", "challenge"] if proof else ["challenge"]:
                    fields = {"scene": step, "revision": state["revision"]}
                    if step == "challenge" and proof:
                        problem(
                            await client.patch(
                                route + "/checkpoint", headers=headers, json=fields
                            ),
                            409,
                            "CV_EXPERIMENT_REQUIRED",
                        )
                        fields.update(proof)
                    advanced = await client.patch(
                        route + "/checkpoint", headers=headers, json=fields
                    )
                    assert advanced.status_code == 200, advanced.text
                    state = advanced.json()
                saved = (await client.get(route, headers=headers)).json()
                assert saved["scene"] == "challenge"
                for item in state["lesson"]["items"]:
                    answer = await client.post(
                        route + "/attempts",
                        headers=headers,
                        json={
                            "item": item["id"],
                            "answer": item["options"][0]["id"],
                            "revision": state["revision"],
                            "event": str(uuid4()),
                        },
                    )
                    assert answer.status_code == 200, answer.text
                    state = answer.json()["progress"]
                assert state["completed"] and state["mastery"] is None
                assert state["skillCandidate"] is None
                report = (await client.get(route + "/result", headers=headers)).json()
                assert report["worldId"] == "visual_intelligence"
                assert any(item["correct"] is False for item in report["attempts"])

            await station("vi-train-model", {"runId": run_id})
            await station(
                "why-ai-makes-mistakes", {"comparisonId": pair.json()["comparison_id"]}
            )
            await station("vi-vision-mission", None)
            cancellation.set()
            pending = await run("balanced", chosen)
            cancel_id = pending.json()["run_id"]
            assert (
                await client.post(
                    prefix + f"cv/runs/{cancel_id}/cancel", headers=headers
                )
            ).status_code == 200
            await wait(cancel_id, "cancelled")
            assert (await client.get(prefix + "cv/runs", headers=foreign)).json() == {
                "runs": []
            }

    asyncio.run(scenario())
    with Session(engine) as db, db.begin():
        evidence = db.scalars(select(ActivityAttempt)).all()
        assert (
            len(
                [
                    entry
                    for entry in evidence
                    if entry.response["activityType"] == "independent-assessment"
                ]
            )
            == 8
        )
        assert all(
            entry.correct is None for entry in evidence if entry.item == "observe-model"
        )
        member = db.scalar(select(CVTrainingRun.membership_id).limit(1))
    learner_engine = create_engine(runtime, hide_parameters=True)
    with learner_engine.connect() as db, db.begin():
        assert not db.execute(
            text(
                "SELECT has_table_privilege(current_user, 'lubna.cv_training_runs', 'DELETE')"
            )
        ).scalar_one()
        policies = (
            db.execute(
                text("""
            SELECT relrowsecurity AND relforcerowsecurity FROM pg_class
            WHERE oid IN ('lubna.cv_training_runs'::regclass, 'lubna.cv_run_comparisons'::regclass)
        """)
            )
            .scalars()
            .all()
        )
        assert policies == [True, True]
        empty = text("SELECT count(*) FROM lubna.cv_training_runs")
        assert db.execute(empty).scalar_one() == 0
        db.execute(
            text(
                "SELECT set_config('lubna.school_slug', 'synthetic-preview', true), set_config('lubna.preview_mode', 'true', true)"
            )
        )
        assert db.execute(empty).scalar_one() == 0
        db.execute(
            text("SELECT set_config('lubna.cv_membership', :id, true)"),
            {"id": str(member)},
        )
        assert db.execute(empty).scalar_one() == 3
    learner_engine.dispose()


def test_draft_vision_stations_require_preview():
    from app.main import create_app

    with pytest.raises(RuntimeError, match="synthetic Full Journey Preview"):
        create_app(Settings(vision_mission_preview=True, _env_file=None))


@pytest.mark.parametrize("preview_database", ["team"], indirect=True)
def test_isolated_team_testing_keeps_classroom_permissions(preview_database):
    from app.api.teacher import lessons

    engine, runtime, accounts = preview_database
    with pytest.raises(RuntimeError, match="restricted PostgreSQL runtime role"):
        verify_team_testing_runtime(engine)
    with Session(engine) as db:
        researcher = db.scalar(select(Account).where(Account.username == "adult-research"))
        ordinary = db.scalar(select(Account).where(Account.username == "first-learner"))
        memberships = {row.account_id: row for row in db.scalars(select(ClassroomMembership))}
        first = memberships[ordinary.id]
        other = memberships[researcher.id]
        researcher_id = researcher.id

    settings = Settings(
        database_url=runtime.render_as_string(hide_password=False),
        migration_database_url=engine.url.render_as_string(hide_password=False),
        t01_secret_key=secrets.token_urlsafe(36), team_testing=True,
        cv_student_enabled=True, cv_internal_preview_enabled=True, vision_mission_preview=True,
        t04_tutor_preview=True, t14_adult_research_student_id=researcher_id, _env_file=None,
    )
    prefix = f"/v1/schools/{TEAM_TESTING_SCHOOL_SLUG}/"

    async def scenario():
        async with client_for(settings, base_url="http://127.0.0.1:8021") as client:
            async def login(name):
                sign_in = await client.post(prefix + "auth/session", json={
                    "role": "student", "username": name, "password": accounts[name],
                })
                assert sign_in.status_code == 200
                return authorization(sign_in.json()["session_token"])

            ordinary_headers = await login("first-learner")
            adult_headers = await login("adult-research")
            worlds = (await client.get(prefix + "learning/worlds", headers=ordinary_headers)).json()
            assert [world["access"] for world in worlds["worlds"]] == ["open"] + ["locked"] * 4
            assert worlds["microAvailable"] and worlds["tutorPreview"]
            assert "engagementResearch" not in worlds
            assert (await client.get(prefix + "learning/worlds", headers=adult_headers)).json()[
                "engagementResearch"
            ]
            problem(await client.get(prefix + "cv/status", headers=ordinary_headers),
                    403, "WORLD_PREREQUISITES_REQUIRED")
            tutor = await client.post(prefix + "learning/tutor/v1/question", headers=ordinary_headers,
                                      json={"question": "وش البكسل؟"})
            assert tutor.json()["source"]["id"] == "vi01-k-02"
            assert (await client.post(prefix + "learning/preview/reset", headers=ordinary_headers)).status_code == 404
            problem(await client.get("/v1/schools/synthetic-preview/learning/worlds", headers=ordinary_headers),
                    404, "PREVIEW_UNAVAILABLE")
            problem(await client.get(prefix + "learning/worlds", headers={**ordinary_headers, "Host": "invalid.example"}),
                    404, "PREVIEW_UNAVAILABLE")

    asyncio.run(scenario())
    assert {"how-ai-sees", "vi-train-model", "why-ai-makes-mistakes", "vi-vision-mission"} <= lessons(settings).keys()

    runtime_engine = create_engine(runtime, hide_parameters=True)
    try:
        with Session(runtime_engine) as db, db.begin():
            def bind(member, *, active="true", slug=TEAM_TESTING_SCHOOL_SLUG):
                db.execute(text("""
                    SELECT set_config('lubna.team_testing', :active, true),
                        set_config('lubna.preview_mode', 'false', true),
                        set_config('lubna.school_slug', :slug, true),
                        set_config('lubna.cv_membership', :member, true)
                """), {"active": active, "slug": slug, "member": str(member)})

            bind(first.id)
            run_id = uuid4()
            db.add(CVTrainingRun(
                id=run_id, school_id=first.school_id, classroom_id=first.classroom_id,
                membership_id=first.id, dataset_id="fixture", dataset_version="fixture",
                manifest_sha256="0" * 64, category_id="animals", selected_asset_ids=[],
                split_hashes={}, status="queued", stage="queued",
            ))
            db.flush()
            query = select(CVTrainingRun.id)
            assert db.scalars(query).all() == [run_id]
            bind(other.id)
            assert db.scalars(query).all() == []
            bind(first.id, active="false")
            assert db.scalars(query).all() == []
            bind(first.id, slug="synthetic-alpha")
            assert db.scalars(query).all() == []
    finally:
        runtime_engine.dispose()


@pytest.mark.parametrize("target", [
    {"host": "db.example.com"}, {"database": "lubna_preview_old"},
    {"query": {"host": "db.example.com"}}, {"username": "owner"},
])
def test_team_testing_rejects_unsafe_database_targets(target):
    from app.main import create_app

    owner = make_url("postgresql://owner@127.0.0.1:5432/lubna_preview_team_scope_check")
    runtime = owner.set(username="runtime").set(**target)
    with pytest.raises(RuntimeError, match="matching dedicated loopback databases"):
        create_app(Settings(database_url=str(runtime), migration_database_url=str(owner),
                            team_testing=True, _env_file=None))
