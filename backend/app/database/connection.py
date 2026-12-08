from sqlalchemy import Connection, Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.runtime_url(), pool_pre_ping=True, hide_parameters=True
    )


def verify_team_testing_runtime(engine: Engine) -> None:
    with engine.connect() as connection:
        verify_restricted_runtime(connection)
        policies = connection.scalar(text('''
            SELECT count(*) FROM pg_policy
            JOIN pg_class ON pg_class.oid = polrelid
            JOIN pg_namespace ON pg_namespace.oid = relnamespace
            WHERE nspname = 'lubna' AND relname IN ('cv_training_runs', 'cv_run_comparisons')
                AND polname = 'cv_student_team_scope' AND relrowsecurity AND relforcerowsecurity
        '''))
        if policies != 2:
            raise RuntimeError("Team testing requires migration 0012_t18 with forced CV RLS.")


def verify_restricted_runtime(connection: Connection) -> None:
    restricted = connection.scalar(text("""
        SELECT current_user = session_user
            AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)
            AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member = role.oid)
            AND NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'lubna'
                            AND nspowner = role.oid)
            AND NOT EXISTS (SELECT 1 FROM pg_class
                            JOIN pg_namespace ON pg_namespace.oid = relnamespace
                            WHERE nspname = 'lubna' AND relowner = role.oid)
        FROM pg_roles AS role WHERE rolname = current_user
    """))
    if not restricted:
        raise RuntimeError("LABNA requires a restricted PostgreSQL runtime role.")


def verify_hosted_demo_runtime(engine: Engine, slug: str) -> None:
    with engine.connect() as connection:
        verify_restricted_runtime(connection)
        policies = connection.scalar(text('''
            SELECT count(*) FROM pg_class
            JOIN pg_namespace ON pg_namespace.oid = relnamespace
            WHERE nspname = 'lubna' AND relkind = 'r' AND relrowsecurity
                AND relname IN ('schools', 'accounts', 'classroom_memberships',
                               'sessions', 'lesson_progress', 'teacher_events',
                               'micro_assignments', 'micro_events')
        '''))
        if policies != 8:
            raise RuntimeError("Hosted demos require the migrated LABNA schema with RLS.")
        connection.execute(
            text("SELECT set_config('lubna.school_slug', :school, true)"),
            {"school": slug},
        )
        demo = connection.scalar(text('''
            SELECT EXISTS (
                SELECT 1 FROM lubna.schools
                WHERE slug = :school AND display_name = 'Synthetic school' AND NOT preview_only
            )
        '''), {"school": slug})
        if not demo:
            raise RuntimeError("Provision the dedicated synthetic school before starting.")


def verify_hosted_team_runtime(engine: Engine) -> None:
    with engine.connect() as connection:
        policies = connection.scalar(text('''
            SELECT count(*) FROM pg_policy
            JOIN pg_class ON pg_class.oid = polrelid
            JOIN pg_namespace ON pg_namespace.oid = relnamespace
            JOIN pg_roles AS runtime ON runtime.rolname = current_user
            WHERE nspname = 'lubna' AND relname IN ('cv_training_runs', 'cv_run_comparisons')
                AND polname = 'cv_student_hosted_team_scope' AND polroles = ARRAY[runtime.oid]
                AND relrowsecurity AND relforcerowsecurity
                AND has_table_privilege(pg_class.oid, 'SELECT')
                AND has_table_privilege(pg_class.oid, 'INSERT')
                AND NOT has_table_privilege(pg_class.oid, 'DELETE, TRUNCATE, UPDATE')
        '''))
        if policies != 2:
            raise RuntimeError("Hosted team testing requires 0013_t18 with restricted CV policies.")
        update_columns_valid = connection.scalar(text('''
            SELECT bool_and(has_column_privilege('lubna.cv_training_runs', attname, 'UPDATE') =
                (attname IN ('model_id', 'model_sha256', 'artifact_path', 'status', 'stage',
                             'progress', 'result', 'error', 'cancel_requested_at', 'started_at',
                             'completed_at', 'updated_at')))
                AND NOT has_any_column_privilege('lubna.cv_run_comparisons', 'UPDATE')
            FROM pg_attribute WHERE attrelid = 'lubna.cv_training_runs'::regclass
                AND attnum > 0 AND NOT attisdropped
        '''))
        if not update_columns_valid:
            raise RuntimeError("Hosted team testing requires the existing column-scoped CV grants.")


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    factory = sessionmaker(engine, expire_on_commit=False)

    @event.listens_for(factory, "after_begin")
    def apply_school_scope(session, _transaction, connection):
        if (school := session.info.get("school_slug")) is not None:
            connection.execute(
                text("SELECT set_config('lubna.school_slug', :school, true)"),
                {"school": school},
            )
        connection.execute(
            text("SELECT set_config('lubna.preview_mode', :preview, true), "
                 "set_config('lubna.team_testing', :team, true), "
                 "set_config('lubna.hosted_team_testing', :hosted, true)"),
            {
                "preview": str(bool(session.info.get("preview_mode"))).lower(),
                "team": str(bool(session.info.get("team_testing"))).lower(),
                "hosted": str(bool(session.info.get("hosted_team_testing"))).lower(),
            },
        )

    return factory
