import secrets
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session
from test_vision_station_integration import preview_database  # noqa: F401

from app.database.connection import create_session_factory, verify_hosted_team_runtime
from app.database.cv_comparisons import CVRunComparison
from app.database.cv_training import CVTrainingRun, bind_cv_membership
from app.database.models import ClassroomMembership, School
from app.services.seed import create_demo_school


def test_hosted_cv_policies_require_the_exact_active_student_scope(preview_database):  # noqa: F811
    owner, runtime_url, _ = preview_database
    with Session(owner, expire_on_commit=False) as db, db.begin():
        hosted = create_demo_school(db, secrets.token_bytes(32), "synthetic-render")
        other = create_demo_school(db, secrets.token_bytes(32), "synthetic-other")
        member, teacher = db.scalars(
            select(ClassroomMembership)
            .where(ClassroomMembership.classroom_id == hosted.classroom_ids[0])
            .order_by(ClassroomMembership.role)
        ).all()
        other_member = db.scalar(select(ClassroomMembership).where(
            ClassroomMembership.classroom_id == other.classroom_ids[0],
            ClassroomMembership.role == "student",
        ))

    runtime = create_engine(runtime_url, hide_parameters=True)
    try:
        verify_hosted_team_runtime(runtime)
        sessions = create_session_factory(runtime)
        scope = {"school_slug": hosted.slug, "hosted_team_testing": True}
        row = {
            "school_id": member.school_id, "classroom_id": member.classroom_id,
            "membership_id": member.id, "dataset_id": "synthetic-cv",
            "dataset_version": "1.0.0", "manifest_sha256": "0" * 64, "category_id": "fixture",
            "selection_mode": "balanced", "selected_asset_ids": [], "split_hashes": {},
            "status": "queued", "stage": "queued",
        }
        baseline, comparison = uuid4(), uuid4()
        with sessions(info=scope) as db, db.begin():
            bind_cv_membership(db, member.id)
            db.add_all([CVTrainingRun(id=baseline, **row), CVTrainingRun(id=comparison, **row)])
            db.flush()
            db.add(CVRunComparison(
                id=uuid4(), school_id=member.school_id, classroom_id=member.classroom_id,
                membership_id=member.id, v1_run_id=baseline, v2_run_id=comparison,
                change_type="class_balance", rationale="Synthetic test", comparison={},
            ))

        with sessions(info=scope) as db, db.begin():
            bind_cv_membership(db, member.id)
            run = db.get(CVTrainingRun, baseline)
            run.progress = 1
            assert db.scalar(select(CVRunComparison.id)) is not None

        for denied_scope, denied_member in (
            ({**scope, "hosted_team_testing": False}, member.id),
            ({**scope, "preview_mode": True}, member.id),
            ({**scope, "team_testing": True}, member.id),
            ({**scope, "school_slug": other.slug}, member.id),
            (scope, teacher.id),
            (scope, other_member.id),
        ):
            with sessions(info=denied_scope) as db, db.begin():
                bind_cv_membership(db, denied_member)
                assert db.scalar(select(CVTrainingRun.id)) is None
                assert db.scalar(select(CVRunComparison.id)) is None

        with pytest.raises(DBAPIError) as rejected, sessions(info=scope) as db, db.begin():
            bind_cv_membership(db, other_member.id)
            db.add(CVTrainingRun(id=uuid4(), **row))
        assert rejected.value.orig.sqlstate == "42501"

        with Session(owner) as db, db.begin():
            db.scalar(select(School).where(School.slug == hosted.slug)).display_name = "Changed"
        with sessions(info=scope) as db, db.begin():
            bind_cv_membership(db, member.id)
            assert db.scalar(select(CVTrainingRun.id)) is None
    finally:
        runtime.dispose()
