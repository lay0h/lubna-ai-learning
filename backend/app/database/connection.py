from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.runtime_url(), pool_pre_ping=True, hide_parameters=True
    )


def verify_team_testing_runtime(engine: Engine) -> None:
    with engine.connect() as connection:
        restricted = connection.scalar(text("""
            SELECT NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb)
                AND NOT EXISTS (SELECT 1 FROM pg_auth_members WHERE member = role.oid)
                AND NOT EXISTS (SELECT 1 FROM pg_namespace WHERE nspname = 'lubna'
                                AND nspowner = role.oid)
                AND NOT EXISTS (SELECT 1 FROM pg_class
                                JOIN pg_namespace ON pg_namespace.oid = relnamespace
                                WHERE nspname = 'lubna' AND relowner = role.oid)
            FROM pg_roles AS role WHERE rolname = current_user
        """))
        if not restricted:
            raise RuntimeError("Team testing requires a restricted PostgreSQL runtime role.")
        policies = connection.scalar(text("""
            SELECT count(*) FROM pg_policy
            JOIN pg_class ON pg_class.oid = polrelid
            JOIN pg_namespace ON pg_namespace.oid = relnamespace
            WHERE nspname = 'lubna' AND relname IN ('cv_training_runs', 'cv_run_comparisons')
                AND polname = 'cv_student_team_scope' AND relrowsecurity AND relforcerowsecurity
        """))
        if policies != 2:
            raise RuntimeError("Team testing requires migration 0012_t18 with forced CV RLS.")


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
                 "set_config('lubna.team_testing', :team, true)"),
            {
                "preview": str(bool(session.info.get("preview_mode"))).lower(),
                "team": str(bool(session.info.get("team_testing"))).lower(),
            },
        )

    return factory
