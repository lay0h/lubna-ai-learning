"""Run the unified release against the disposable database with mocked OpenAI HTTP."""

import argparse
import json
import os
from pathlib import Path

import uvicorn

from app.config import TEAM_TESTING_SCHOOL_SLUG, Settings
from app.services.reviewed_rag import ProviderUnavailable, RagProvider


PROMPT = "وش البكسل؟"
FOLLOW_UP = "كيف تكوّن البكسلات الصورة؟"
FIRST_ANSWER = "البكسل مربع صغير ملوّن في الصورة."
FOLLOW_UP_ANSWER = "المربعات الملوّنة تجتمع جنب بعض، ومنها تشوف الصورة كاملة."
FAILURE_PROMPT = "اشرح لي ألوان البكسل"


def mock_openai(self, url, body, key, timeout):
    assert key == "release-smoke-in-memory-only" and timeout > 0
    if url == "https://api.openai.com/v1/embeddings":
        assert body["model"] == "text-embedding-3-large"
        question, = body["input"]
        if question in (FAILURE_PROMPT, f"{FOLLOW_UP}\n{FAILURE_PROMPT}"):
            raise ProviderUnavailable("Synthetic provider failure.")
        assert question in (PROMPT, f"{PROMPT}\n{FOLLOW_UP}")
        return {"model": body["model"], "data": [{"index": 0, "embedding": [1.0] + [0.0] * 3071}]}
    assert url == "https://api.openai.com/v1/responses"
    assert body["model"] == "gpt-5.4-mini-2026-03-17" and body["store"] is False
    messages = body["input"]
    assert messages[0]["role"] == "system" and messages[-1]["role"] == "user"
    question = messages[-1]["content"]
    if FOLLOW_UP in question:
        assert FIRST_ANSWER in question and PROMPT in question
        answer = FOLLOW_UP_ANSWER
    else:
        assert PROMPT in question
        answer = FIRST_ANSWER
    return {"status": "completed", "output": [{"type": "message", "content": [
        {"type": "output_text", "text": answer},
    ]}]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("runtime-dir", "web-dir", "dataset", "rag-dir"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    database = json.loads((args.runtime_dir / "team-testing-db.local.json").read_text(encoding="utf-8-sig"))
    accounts = json.loads((args.runtime_dir / "team-testing-accounts.local.json").read_text(encoding="utf-8-sig"))
    if accounts["slug"] != TEAM_TESTING_SCHOOL_SLUG:
        parser.error("This test requires the synthetic team-testing fixture.")
    for name in tuple(os.environ):
        if name.startswith("LUBNA_"):
            os.environ.pop(name)
    config = Settings(
        _env_file=None, database_url=database["runtime"], migration_database_url=database["owner"],
        t01_secret_key=database["key"], team_testing=True, flutter_web_dir=args.web_dir.resolve(),
        cv_student_enabled=True, cv_internal_preview_enabled=True, vision_mission_preview=True,
        cv_dataset_root=args.dataset.resolve(), cv_model_dir=args.runtime_dir.resolve() / "cv-models",
        t04_reviewed_rag_dir=args.rag_dir.resolve(),
        t04_reviewed_rag_provider="openai", t04_reviewed_rag_external_authorized=True,
        t04_reviewed_rag_openai_key="release-smoke-in-memory-only",
        t04_reviewed_rag_student_id=accounts["adult_research_student_id"],
        t14_adult_research_student_id=accounts["adult_research_student_id"],
    )
    config.validate_team_testing_database()
    if config.runtime_url().database != "lubna_preview_team_release_smoke" or config.runtime_url().port != 55472:
        parser.error("Use the dedicated release smoke database on loopback port 55472.")
    RagProvider._request = mock_openai
    from app.main import create_app

    uvicorn.run(create_app(config), host="127.0.0.1", port=8032, access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
