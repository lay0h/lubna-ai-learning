"""Load synthetic T01 records into a disposable local PostgreSQL database."""

import json
import secrets
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.connection import create_database_engine
from app.database.models import (
    PREVIEW_SCHOOL_SLUG,
    Account,
    Classroom,
    ClassroomMembership,
    EnrollmentCode,
    School,
    StudentProfile,
)
from app.services.access import enrollment_digest
from app.services.passwords import hash_password


@dataclass(frozen=True)
class DemoSchool:
    slug: str
    classroom_ids: tuple[UUID, UUID]
    classroom_code: str = field(repr=False)
    teacher_password: str = field(repr=False)
    student_password: str = field(repr=False)


def create_demo_school(db: Session, key: bytes, slug: str) -> DemoSchool:
    if db.scalar(select(School.id).where(School.slug == slug)) is not None:
        raise ValueError("The synthetic school already exists.")

    preview_only = slug == PREVIEW_SCHOOL_SLUG
    school = School(slug=slug, display_name="Synthetic school", preview_only=preview_only)
    db.add(school)
    db.flush()
    first = Classroom(school_id=school.id, display_name="Synthetic classroom A")
    second = Classroom(school_id=school.id, display_name="Synthetic classroom B")
    teacher_password = secrets.token_urlsafe(20)
    student_password = secrets.token_urlsafe(20)
    teacher = Account(
        school_id=school.id,
        username="teacher",
        username_key="teacher",
        role="teacher",
        display_name="Synthetic teacher",
        password_hash=hash_password(teacher_password),
    )
    student = Account(
        school_id=school.id,
        username="student",
        username_key="student",
        role="student",
        display_name="Synthetic student",
        password_hash=hash_password(student_password),
    )
    db.add_all([first, second, teacher, student])
    db.flush()
    code = secrets.token_hex(12).upper()
    now = datetime.now(UTC)
    db.add_all(
        [
            ClassroomMembership(
                school_id=school.id,
                classroom_id=first.id,
                account_id=teacher.id,
                role="teacher",
            ),
            ClassroomMembership(
                school_id=school.id,
                classroom_id=second.id,
                account_id=teacher.id,
                role="teacher",
            ),
            ClassroomMembership(
                school_id=school.id,
                classroom_id=first.id,
                account_id=student.id,
                role="student",
            ),
            EnrollmentCode(
                school_id=school.id,
                classroom_id=first.id,
                code_digest=enrollment_digest(key, school.id, code),
                created_at=now,
                expires_at=now + timedelta(hours=24),
                preview_only=preview_only,
            ),
            StudentProfile(school_id=school.id, student_id=student.id),
        ]
    )
    return DemoSchool(
        slug, (first.id, second.id), code, teacher_password, student_password
    )


def main() -> None:
    settings = Settings()
    url = settings.runtime_url()
    if (
        url.host not in {"127.0.0.1", "::1"}
        or url.query
        or not (url.database or "").startswith(("lubna_dev_", "lubna_test_", "lubna_preview_"))
    ):
        raise SystemExit(
            "Seed only a disposable loopback database named lubna_dev_… or lubna_test_…."
        )
    engine = create_database_engine(settings)
    try:
        with Session(engine) as db, db.begin():
            demo = create_demo_school(db, settings.access_key(), "synthetic")
        print(json.dumps(asdict(demo), default=str, indent=2))
    finally:
        engine.dispose()


if __name__ == "__main__":
    main()
