"""Serve the integrated classroom journey from a dedicated loopback database."""

import argparse
import json
import os
import tempfile
from pathlib import Path

import uvicorn

from app.config import TEAM_TESTING_SCHOOL_SLUG, Settings
from app.services.cv_dataset import DatasetRegistry

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / ".venv/runtime"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", required=True, type=Path)
    parser.add_argument("--port", type=int, default=8021)
    parser.add_argument("--model-dir", type=Path, default=Path(tempfile.gettempdir()) / "labna-team-testing-models")
    parser.add_argument("--adult-research", action="store_true")
    parser.add_argument("--tutor-model-port", type=int)
    parser.add_argument("--runtime-dir", type=Path, default=LOCAL)
    parser.add_argument("--web-dir", type=Path, default=ROOT / "apps/student/build/team-testing")
    parser.add_argument("--reviewed-rag-dir", type=Path)
    parser.add_argument("--reviewed-embedding-port", type=int)
    args = parser.parse_args()
    db = json.loads((args.runtime_dir / "team-testing-db.local.json").read_text(encoding="utf-8-sig"))
    accounts = json.loads((args.runtime_dir / "team-testing-accounts.local.json").read_text(encoding="utf-8-sig"))
    if accounts["slug"] != TEAM_TESTING_SCHOOL_SLUG:
        parser.error("The credential fixture must belong to the dedicated team school.")
    build = args.web_dir.resolve()
    if not (build / "index.html").is_file():
        parser.error("Build the team-testing Flutter web bundle first.")
    if args.adult_research and not (build / "t14-runtime/face_landmarker.task").is_file():
        parser.error("Stage the reviewed Face Landmarker assets before enabling adult research.")
    dataset = args.dataset.resolve()
    DatasetRegistry(dataset)
    settings = Settings(
        _env_file=None, database_url=db["runtime"], migration_database_url=db["owner"],
        t01_secret_key=db["key"], team_testing=True, flutter_web_dir=build,
        full_journey_preview=False, discovery_preview=False, local_demo_passwords=False,
        session_ttl_seconds=7200, t04_tutor_preview=True,
        t04_local_model_port=args.tutor_model_port, t15_provider="bank",
        t04_reviewed_rag_dir=args.reviewed_rag_dir.resolve() if args.reviewed_rag_dir else None,
        t04_reviewed_rag_student_id=accounts["adult_research_student_id"] if args.reviewed_rag_dir else None,
        t04_reviewed_rag_embedding_port=args.reviewed_embedding_port,
        cv_student_enabled=True, cv_internal_preview_enabled=True, vision_mission_preview=True,
        cv_dataset_root=dataset, cv_model_dir=args.model_dir.resolve(),
        cv_runtime_budget_seconds=480,
        t14_adult_research_student_id=accounts["adult_research_student_id"] if args.adult_research else None,
    )
    settings.validate_team_testing_database()
    # app.main also creates a default application on import. Bind it to this same local target.
    os.environ.update(
        LUBNA_DATABASE_URL=db["runtime"], LUBNA_MIGRATION_DATABASE_URL=db["owner"],
        LUBNA_T01_SECRET_KEY=db["key"], LUBNA_TEAM_TESTING="true",
        LUBNA_FULL_JOURNEY_PREVIEW="false", LUBNA_DISCOVERY_PREVIEW="false",
        LUBNA_LOCAL_DEMO_PASSWORDS="false", LUBNA_T15_PROVIDER="bank",
    )
    if settings.t04_reviewed_rag_dir is not None:
        os.environ.update(
            LUBNA_T04_REVIEWED_RAG_DIR=str(settings.t04_reviewed_rag_dir),
            LUBNA_T04_REVIEWED_RAG_STUDENT_ID=str(settings.t04_reviewed_rag_student_id),
        )
        if settings.t04_local_model_port and settings.t04_reviewed_rag_embedding_port:
            os.environ.update(
                LUBNA_T04_LOCAL_MODEL_PORT=str(settings.t04_local_model_port),
                LUBNA_T04_REVIEWED_RAG_EMBEDDING_PORT=str(settings.t04_reviewed_rag_embedding_port),
            )
    from app.main import create_app

    uvicorn.run(
        create_app(settings), host="127.0.0.1", port=args.port,
        access_log=False, proxy_headers=False,
    )


if __name__ == "__main__":
    main()
