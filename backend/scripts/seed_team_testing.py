"""Seed synthetic learners and a teacher in the dedicated team test database."""

import json
import secrets
from dataclasses import asdict
from pathlib import Path

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import TEAM_TESTING_RESEARCH_USERNAME, TEAM_TESTING_SCHOOL_SLUG, Settings
from app.database.models import Account, ClassroomMembership, School, StudentProfile
from app.services.passwords import hash_password
from app.services.seed import create_demo_school

OUTPUT = Path(__file__).resolve().parents[2] / ".venv/runtime/team-testing-accounts.local.json"


def main():
    settings = Settings()
    settings.validate_team_testing_database()
    if not settings.team_testing or settings.full_journey_preview:
        raise RuntimeError("Enable team testing with normal classroom permissions before seeding.")
    if OUTPUT.exists():
        raise RuntimeError("The local team test account file already exists.")
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(settings.migration_url(), hide_parameters=True)
    try:
        password = secrets.token_urlsafe(24)
        with Session(engine, expire_on_commit=False) as db, db.begin():
            demo = create_demo_school(db, settings.access_key(), TEAM_TESTING_SCHOOL_SLUG)
            school_id = db.scalar(select(School.id).where(School.slug == demo.slug))
            researcher = Account(
                school_id=school_id, username=TEAM_TESTING_RESEARCH_USERNAME,
                username_key=TEAM_TESTING_RESEARCH_USERNAME, role="student",
                display_name="Adult research test account", password_hash=hash_password(password),
            )
            db.add(researcher)
            db.flush()
            db.add_all([
                StudentProfile(school_id=school_id, student_id=researcher.id),
                ClassroomMembership(
                    school_id=school_id, classroom_id=demo.classroom_ids[0],
                    account_id=researcher.id, role="student",
                ),
            ])
        credentials = {
            **asdict(demo), "adult_research_username": researcher.username,
            "adult_research_password": password, "adult_research_student_id": researcher.id,
        }
        with OUTPUT.open("x", encoding="utf-8") as file:
            json.dump(credentials, file, default=str, indent=2)
    finally:
        engine.dispose()
    print("Saved synthetic account credentials in the ignored team-testing account file.")


if __name__ == "__main__":
    main()
