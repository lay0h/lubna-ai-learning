"""Create one synthetic, isolated student preview school in Supabase lubna-dev.

Credentials are written only to the ignored local backend/.venv directory and
are never printed. The script refuses unverified TLS, the wrong migration
revision, an unsafe runtime role, or an already populated preview school.
"""

import json
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.database.models import (
    Account,
    AuthRateBucket,
    Classroom,
    ClassroomMembership,
    EnrollmentCode,
    PREVIEW_SCHOOL_SLUG,
    School,
    StudentProfile,
)
from app.services.access import enrollment_digest
from app.services.passwords import hash_password

ROOT = Path(__file__).resolve().parents[2]
CREDENTIALS_PATH = ROOT / ".venv" / "runtime" / "synthetic-preview.local.json"
EXPECTED_REVISION = "0007_t03"
STUDENT_USERNAMES = ("preview-learner-one", "preview-learner-two")


def _verified_tls_url(url) -> bool:
    query = dict(url.query)
    ca_file = query.get("sslrootcert")
    return (
        query.get("sslmode") == "verify-full"
        and (
            ca_file == "system"
            or (isinstance(ca_file, str) and Path(ca_file).is_file())
        )
    )


def _require_verified_tls(connection, label: str) -> None:
    raw = connection.connection.driver_connection
    if not getattr(getattr(raw, "pgconn", None), "ssl_in_use", False):
        raise SystemExit(f"{label} did not negotiate TLS; no preview data was seeded.")


def _inspect_connection(connection, *, migration: bool) -> None:
    row = connection.execute(
        text(
            "SELECT current_database(), rolsuper, rolbypassrls "
            "FROM pg_catalog.pg_roles WHERE rolname = current_user"
        )
    ).one()
    if row.rolsuper:
        raise SystemExit("The configured database role must not be superuser.")
    if migration and not row.rolbypassrls:
        raise SystemExit("The seed requires the configured migration-only role.")
    if not migration and row.rolbypassrls:
        raise SystemExit("The runtime role must not bypass RLS.")


def _verify_connections(settings: Settings) -> None:
    if not settings.full_journey_preview:
        raise SystemExit("Set LUBNA_FULL_JOURNEY_PREVIEW=true before seeding.")
    runtime_url = settings.runtime_url()
    migration_url = settings.migration_url()
    if (
        not runtime_url.host
        or not runtime_url.host.endswith(".pooler.supabase.com")
        or not _verified_tls_url(runtime_url)
        or not _verified_tls_url(migration_url)
        or runtime_url.host != migration_url.host
        or runtime_url.port != migration_url.port
        or runtime_url.database != migration_url.database
        or runtime_url.username == migration_url.username
    ):
        raise SystemExit(
            "Runtime and migration URLs must target the same Supabase pooler "
            "with verify-full TLS and distinct roles."
        )

    runtime_engine = create_engine(runtime_url, pool_pre_ping=True, hide_parameters=True)
    migration_engine = create_engine(migration_url, pool_pre_ping=True, hide_parameters=True)
    try:
        with runtime_engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            _require_verified_tls(connection, "Runtime connection")
            _inspect_connection(connection, migration=False)
        with migration_engine.connect() as connection, connection.begin():
            connection.exec_driver_sql("SET TRANSACTION READ ONLY")
            _require_verified_tls(connection, "Migration connection")
            _inspect_connection(connection, migration=True)
            revision = connection.execute(
                text("SELECT version_num FROM public.lubna_alembic_version")
            ).scalar_one_or_none()
            if revision != EXPECTED_REVISION:
                raise SystemExit(
                    "Apply the reviewed migration chain before creating preview records."
                )
    finally:
        runtime_engine.dispose()
        migration_engine.dispose()


def _credentials_payload(code: str, rows: list[dict]) -> str:
    return json.dumps(
        {
            "notice": "Synthetic development accounts only. Do not commit this file.",
            "schoolSlug": PREVIEW_SCHOOL_SLUG,
            "classroomCode": code,
            "students": rows,
        },
        ensure_ascii=False,
        indent=2,
    )


def seed(settings: Settings) -> bool:
    _verify_connections(settings)
    if CREDENTIALS_PATH.exists():
        print("Synthetic preview credentials already exist locally; seed was not changed.")
        return False

    migration_engine = create_engine(
        settings.migration_url(), pool_pre_ping=True, hide_parameters=True
    )
    code = secrets.token_hex(16).upper()
    now = datetime.now(UTC)
    credential_rows = []
    temporary_credentials = CREDENTIALS_PATH.with_suffix(".tmp")
    CREDENTIALS_PATH.parent.mkdir(parents=True, exist_ok=True)
    try:
        with Session(migration_engine, expire_on_commit=False) as db, db.begin():
            school = db.scalar(
                select(School)
                .where(School.slug == PREVIEW_SCHOOL_SLUG)
                .with_for_update()
            )
            if school is not None:
                if not school.preview_only:
                    raise SystemExit("The preview slug is already owned by a non-preview school.")
                existing = db.scalar(
                    select(Account.id).where(Account.school_id == school.id).limit(1)
                )
                if existing is not None:
                    raise SystemExit(
                        "The preview school already has accounts; refusing to rotate or overwrite them."
                    )
                existing_code = db.scalar(
                    select(EnrollmentCode.id)
                    .where(EnrollmentCode.school_id == school.id)
                    .limit(1)
                )
                if existing_code is not None:
                    raise SystemExit(
                        "The preview school already has enrollment codes; refusing to overwrite them."
                    )
            else:
                school = School(
                    slug=PREVIEW_SCHOOL_SLUG,
                    display_name="LABNA Synthetic Preview",
                    preview_only=True,
                )
                db.add(school)
                db.flush()

            classroom = Classroom(
                school_id=school.id,
                display_name="Synthetic Preview Classroom",
            )
            db.add(classroom)
            db.flush()

            enrollment = EnrollmentCode(
                school_id=school.id,
                classroom_id=classroom.id,
                code_digest=enrollment_digest(settings.access_key(), school.id, code),
                preview_only=True,
                created_at=now,
                expires_at=now + timedelta(days=90),
            )
            db.add(enrollment)
            db.flush()

            for username in STUDENT_USERNAMES:
                password = secrets.token_urlsafe(32)
                account = Account(
                    school_id=school.id,
                    username=username,
                    username_key=username,
                    role="student",
                    display_name=username.replace("-", " ").title(),
                    password_hash=hash_password(password),
                )
                db.add(account)
                db.flush()
                db.add_all(
                    [
                        ClassroomMembership(
                            school_id=school.id,
                            classroom_id=classroom.id,
                            account_id=account.id,
                            role="student",
                            enrollment_code_id=enrollment.id,
                            joined_at=now,
                        ),
                        StudentProfile(school_id=school.id, student_id=account.id),
                    ]
                )
                credential_rows.append({"username": username, "password": password})

            payload = _credentials_payload(code, credential_rows)
            temporary_credentials.write_text(payload, encoding="utf-8")
            os.replace(temporary_credentials, CREDENTIALS_PATH)
    except Exception:
        temporary_credentials.unlink(missing_ok=True)
        CREDENTIALS_PATH.unlink(missing_ok=True)
        raise
    finally:
        migration_engine.dispose()

    print("Synthetic preview school provisioned. Credentials are stored in the ignored local file.")
    return True


if __name__ == "__main__":
    seed(Settings())
