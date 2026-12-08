import asyncio
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.cv_training import CVTrainingRun
from app.database.models import School
from test_access_api import authorization, client_for, path
from test_cv_api import cv_preview, preview_database, sign_in

def _persist_runs(engine, school, membership_id, classroom_id):
    with Session(engine) as db, db.begin():
        db.info["school_slug"] = school.slug
        school_id = db.scalar(select(School.id).where(School.slug == school.slug))
        common = dict(
            school_id=school_id, classroom_id=classroom_id, membership_id=membership_id,
            dataset_id="lubna-interest-collections", dataset_version="2.0.0-candidate",
            manifest_sha256="a" * 64, category_id="animals",
            split_hashes={"validation": "c" * 64, "test": "b" * 64},
            status="completed", stage="completed", progress=100,
            result={"model_config": {"backbone": "MobileNetV2"},
              "preprocessing": {"image_size": [224, 224]},
              "training_class_counts": {"cat": 10, "dog": 10},
              "test_evaluated": True, "test_split_sha256": "b" * 64,
              "evaluation_config": {
                  "protocol": "t05-fixed-splits-v1", "metric_names": ["accuracy", "macro_f1"],
                  "test_is_held_out": True,
              },
              "metrics": {"test": {"accuracy": 0.8, "macro_f1": 0.78}}},
        )
        first = CVTrainingRun(id=uuid4(), selection_mode="balanced",
            selected_asset_ids=[f"{i:024x}" for i in range(20)], **common)
        second = CVTrainingRun(id=uuid4(), selection_mode="balanced",
            selected_asset_ids=[f"{i:024x}" for i in range(1, 21)], **common)
        imbalance_result = {**common["result"], "training_class_counts": {"cat": 10, "dog": 9}}
        third = CVTrainingRun(id=uuid4(), selection_mode="class_balance_experiment",
            selected_asset_ids=[f"{i:024x}" for i in range(1, 20)], **{**common, "result": imbalance_result})
        db.add_all([first, second, third])
        return first.id, second.id, third.id

def test_comparison_is_authenticated_scoped_and_persisted(cv_preview):
    settings, engine, alpha, beta = cv_preview
    async def scenario():
        async with client_for(settings, "http://127.0.0.1") as client:
            alpha_session = await sign_in(client, alpha, "student")
            beta_session = await sign_in(client, beta, "student")
            v1, v2, v3 = _persist_runs(engine, alpha, alpha_session["membership_id"], alpha_session["classroom"]["id"])
            headers = authorization(alpha_session["session_token"])
            body = {"v1_run_id": str(v1), "v2_run_id": str(v2),
                    "change_type": "data_quality_improvement",
                    "rationale": "Replaced similar examples with diverse samples."}
            response = await client.post(path(alpha, "cv/comparisons"), headers=headers, json=body)
            assert response.status_code == 201, response.text
            result = response.json()
            assert result["comparable"] is True
            assert result["student_mastery_emitted"] is False
            assert result["training_data_change"]["changed"] is True

            balance_body = {"v1_run_id": str(v1), "v2_run_id": str(v3),
                    "change_type": "class_balance",
                    "rationale": "Reduced one class to simulate an imbalance."}
            balance_response = await client.post(path(alpha, "cv/comparisons"), headers=headers, json=balance_body)
            assert balance_response.status_code == 201, balance_response.text
            balance_result = balance_response.json()
            assert balance_result["comparable"] is True
            assert balance_result["training_data_change"]["v1_class_counts"] == {"cat": 10, "dog": 10}
            assert balance_result["training_data_change"]["v2_class_counts"] == {"cat": 10, "dog": 9}

            foreign = await client.post(path(beta, "cv/comparisons"), headers=authorization(beta_session["session_token"]), json=body)
            assert foreign.status_code == 404
            assert foreign.json()["code"] == "CV_RUN_NOT_FOUND"
    asyncio.run(scenario())