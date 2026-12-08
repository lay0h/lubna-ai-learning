"""Provision T01 grants for the isolated local CV preview and its integration tests."""

from sqlalchemy import create_engine, text

from app.config import Settings


def grant_runtime(engine, runtime):
    """Migrations grant the T03/T16/CV privileges. T01 grants are configured separately."""
    owner = engine.url
    if (
        owner.host != runtime.host
        or runtime.host not in {"127.0.0.1", "::1", "localhost"}
        or owner.port != runtime.port
        or owner.database != runtime.database
        or not (runtime.database or "").startswith("lubna_preview_")
        or not runtime.username
        or runtime.username == owner.username
        or owner.query
        or runtime.query
    ):
        raise RuntimeError(
            "Use distinct roles and a dedicated loopback vision preview database."
        )
    target = engine.dialect.identifier_preparer.quote(runtime.username)
    with engine.begin() as db:
        if not db.scalar(
            text(
                "SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb) "
                "AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member=pg_roles.oid) "
                "FROM pg_roles WHERE rolname=:runtime"
            ),
            {"runtime": runtime.username},
        ):
            raise RuntimeError("The local runtime role must be restricted.")
        db.exec_driver_sql(f"GRANT USAGE ON SCHEMA lubna TO {target}")
        for table in ("schools", "classrooms", "classroom_enrollment_codes"):
            db.exec_driver_sql(
                f"GRANT SELECT, UPDATE (id) ON lubna.{table} TO {target}"
            )
        for table in ("accounts", "classroom_memberships"):
            db.exec_driver_sql(
                f"GRANT SELECT, INSERT, UPDATE (id) ON lubna.{table} TO {target}"
            )
        for table in ("student_avatar_accessories", "student_interests"):
            db.exec_driver_sql(
                f"GRANT SELECT, INSERT, DELETE ON lubna.{table} TO {target}"
            )
        db.exec_driver_sql(
            f"GRANT SELECT, INSERT, UPDATE (revoked_at) ON lubna.sessions TO {target}"
        )
        db.exec_driver_sql(
            f"GRANT SELECT, INSERT, UPDATE ON lubna.auth_rate_buckets TO {target}"
        )
        db.exec_driver_sql(
            "GRANT SELECT, INSERT, UPDATE (body_color, light_color, eye_color, visor_color, "
            "fly_enabled, preferred_activity_key, onboarding_completed_at, version, updated_at) "
            f"ON lubna.student_profiles TO {target}"
        )


def main():
    settings = Settings()
    engine = create_engine(settings.migration_url(), hide_parameters=True)
    try:
        grant_runtime(engine, settings.runtime_url())
    finally:
        engine.dispose()
    print("Local synthetic vision runtime permissions configured.")


if __name__ == "__main__":
    main()
