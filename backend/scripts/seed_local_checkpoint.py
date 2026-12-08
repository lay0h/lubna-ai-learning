"""Create synthetic accounts for one of the checkpoint's loopback launch modes."""

import argparse
import json
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import PREVIEW_SCHOOL_SLUG, ClassroomMembership, School
from app.database.teacher import TeacherEvent
from app.services.seed import create_demo_school

ROOT = Path(__file__).resolve().parents[2]
LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("journey", "classroom"))
    args = parser.parse_args()
    settings = Settings()
    runtime, owner = settings.runtime_url(), settings.migration_url()
    if (
        owner.host not in LOOPBACK or owner.host != runtime.host or owner.port != runtime.port
        or owner.database != runtime.database or not owner.database.startswith("lubna_preview_")
        or owner.username == runtime.username or owner.query or runtime.query
    ):
        parser.error("Use separate roles on a dedicated loopback lubna_preview_* database.")

    preview = args.mode == "journey"
    slug = PREVIEW_SCHOOL_SLUG if preview else "synthetic-teacher"
    output = ROOT / ".venv" / "runtime" / f"checkpoint-{args.mode}.local.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        parser.error("A local credential file already exists for this mode.")

    engine = create_engine(owner, hide_parameters=True)
    try:
        with Session(engine) as db, db.begin():
            demo = create_demo_school(db, settings.access_key(), slug)
            if not preview:
                student = db.scalars(
                    select(ClassroomMembership)
                    .join(School, School.id == ClassroomMembership.school_id)
                    .where(School.slug == slug, ClassroomMembership.role == "student")
                ).one()
                db.add(TeacherEvent(
                    event_id=uuid4(), school_id=student.school_id, classroom_id=student.classroom_id,
                    kind="approval-requested",
                    payload={
                        "student_id": str(student.id), "skill_id": "ai-literacy",
                        "from_level": 1, "to_level": 2, "reason": "Synthetic checkpoint review.",
                    },
                ))
        credentials = asdict(demo)
        if preview:
            credentials.pop("teacher_password")
        with output.open("x", encoding="utf-8") as file:
            json.dump(credentials, file, default=str, indent=2)
        print(f"Saved synthetic credentials in {output.relative_to(ROOT)}")
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
