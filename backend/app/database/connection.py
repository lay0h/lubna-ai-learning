from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings


def create_database_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.runtime_url(), pool_pre_ping=True, hide_parameters=True
    )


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
            text("SELECT set_config('lubna.preview_mode', :enabled, true)"),
            {"enabled": "true" if session.info.get("preview_mode") else "false"},
        )

    return factory
