"""Add synthetic preview isolation and constrain preview-only progress resets.

This migration is intentionally additive. It keeps the T01 accounts and existing
profile values intact and grants no delete capability outside the three T03
learning tables. The restrictive DELETE policies only permit the runtime role
to delete rows when the request scope is the dedicated synthetic preview school.
"""

from pathlib import Path

import sqlalchemy as sa
from alembic import context, op

from app.config import Settings

revision = "0007_t03"
down_revision = "0006_t03"
branch_labels = None
depends_on = None

SCHEMA = "lubna"
PREVIEW_SLUG = "synthetic-preview"
LEARNING_TABLES = ("lesson_progress", "activity_attempts", "activity_hints")


def _verified_supabase_url(url) -> bool:
    query = dict(url.query)
    root = query.get("sslrootcert")
    host = url.host or ""
    return (
        (host.endswith(".supabase.com") or host.endswith(".supabase.co"))
        and query.get("sslmode") == "verify-full"
        and (root == "system" or (isinstance(root, str) and Path(root).is_file()))
    )


def _runtime_role() -> str:
    settings = Settings()
    runtime_url = settings.runtime_url()
    migration_url = settings.migration_url()
    migration_role = migration_url.username
    if not runtime_url.username or not migration_role or runtime_url.username == migration_role:
        raise RuntimeError("Runtime and migration database roles must be distinct.")

    runtime_role = runtime_url.username
    if not context.is_offline_mode():
        remote_hosts = (runtime_url.host or "", migration_url.host or "")
        loopback_hosts = {"localhost", "127.0.0.1", "::1"}
        is_remote = any(host not in loopback_hosts for host in remote_hosts)
        if is_remote and (
            not all(
                _verified_supabase_url(url) for url in (runtime_url, migration_url)
            )
            or runtime_url.host != migration_url.host
            or runtime_url.port != migration_url.port
            or runtime_url.database != migration_url.database
        ):
            raise RuntimeError(
                "Remote migration requires matching Supabase runtime and migration "
                "connections with sslmode=verify-full and trusted CA roots."
            )

        if is_remote:
            # Supabase pooler usernames include a project-ref suffix, while
            # PostgreSQL reports the underlying database role without it.
            # Check the server-reported authenticated and effective roles so
            # the guard validates the real role instead of the pooler login
            # string. The TLS hostname check is enforced by libpq on connect.
            runtime_engine = sa.create_engine(
                runtime_url,
                poolclass=sa.pool.NullPool,
                hide_parameters=True,
                connect_args={"connect_timeout": 15},
            )
            try:
                with runtime_engine.connect() as connection:
                    runtime_identity = connection.execute(
                        sa.text(
                            "SELECT current_database(), session_user::text, "
                            "current_user::text, "
                            "COALESCE((SELECT rolsuper FROM pg_catalog.pg_roles "
                            "WHERE rolname = session_user), true), "
                            "COALESCE((SELECT rolbypassrls FROM pg_catalog.pg_roles "
                            "WHERE rolname = session_user), true), "
                            "COALESCE((SELECT rolsuper FROM pg_catalog.pg_roles "
                            "WHERE rolname = current_user), true), "
                            "COALESCE((SELECT rolbypassrls FROM pg_catalog.pg_roles "
                            "WHERE rolname = current_user), true)"
                        )
                    ).one_or_none()
            finally:
                runtime_engine.dispose()

            migration_identity = op.get_bind().execute(
                sa.text("SELECT current_database(), current_user::text")
            ).one()
            if runtime_identity is None:
                raise RuntimeError("Could not verify the runtime database role.")
            (
                runtime_database,
                authenticated_role,
                effective_role,
                authenticated_superuser,
                authenticated_bypassrls,
                effective_superuser,
                effective_bypassrls,
            ) = runtime_identity
            if (
                runtime_database != migration_identity[0]
                or effective_role != authenticated_role
                or effective_role == migration_identity[1]
                or authenticated_superuser
                or authenticated_bypassrls
                or effective_superuser
                or effective_bypassrls
            ):
                raise RuntimeError(
                    "The runtime database role must be distinct and must not be "
                    "superuser or bypass RLS."
                )
            runtime_role = effective_role

        reserved_slug = op.get_bind().execute(
            sa.text(
                f"SELECT EXISTS (SELECT 1 FROM {SCHEMA}.schools "
                "WHERE slug = :slug)"
            ),
            {"slug": PREVIEW_SLUG},
        ).scalar_one()
        if reserved_slug:
            raise RuntimeError(
                "The reserved synthetic-preview school slug is already in use."
            )
        if not is_remote:
            row = op.get_bind().execute(
                sa.text(
                    "SELECT rolsuper, rolbypassrls FROM pg_catalog.pg_roles "
                    "WHERE rolname = :role"
                ),
                {"role": runtime_role},
            ).one_or_none()
            if row is None or row.rolsuper or row.rolbypassrls:
                raise RuntimeError(
                    "The runtime database role must not be superuser or bypass RLS."
                )
    return runtime_role


def upgrade() -> None:
    runtime_role = _runtime_role()
    quoted_role = op.get_context().dialect.identifier_preparer.quote(runtime_role)

    op.add_column(
        "schools",
        sa.Column("preview_only", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        op.f("ck_schools_synthetic_preview_slug"),
        "schools",
        f"preview_only = (slug = '{PREVIEW_SLUG}')",
        schema=SCHEMA,
    )
    op.create_index(
        "uq_schools_single_synthetic_preview",
        "schools",
        ["preview_only"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("preview_only"),
    )
    op.add_column(
        "classroom_enrollment_codes",
        sa.Column("preview_only", sa.Boolean(), nullable=False, server_default=sa.false()),
        schema=SCHEMA,
    )

    for table in LEARNING_TABLES:
        op.execute(f"ALTER TABLE {SCHEMA}.{table} FORCE ROW LEVEL SECURITY")
        op.execute(
            f"""
            CREATE POLICY preview_only_delete_guard ON {SCHEMA}.{table}
            AS RESTRICTIVE FOR DELETE TO {quoted_role}
            USING (
                current_setting('lubna.preview_mode', true) = 'true'
                AND EXISTS (
                    SELECT 1 FROM {SCHEMA}.schools AS s
                    WHERE s.id = {table}.school_id
                      AND s.slug = '{PREVIEW_SLUG}'
                      AND s.preview_only
                )
            )
            """
        )

    # Existing grants are column-scoped; add permission for the new visor field.
    op.execute(
        f"GRANT UPDATE (visor_color) ON {SCHEMA}.student_profiles TO {quoted_role}"
    )
    op.execute(
        f"GRANT SELECT, INSERT, UPDATE, DELETE ON {SCHEMA}.lesson_progress TO {quoted_role}"
    )
    op.execute(
        f"GRANT SELECT, INSERT, DELETE ON {SCHEMA}.activity_attempts TO {quoted_role}"
    )
    op.execute(
        f"GRANT SELECT, INSERT, DELETE ON {SCHEMA}.activity_hints TO {quoted_role}"
    )


def downgrade() -> None:
    # Preview records and newly saved visor colors may exist after deployment.
    # Refuse to remove the safeguards or drop this data-bearing metadata.
    op.execute(
        f"""
        DO $$ BEGIN
          IF EXISTS (
            SELECT 1 FROM {SCHEMA}.schools WHERE preview_only
          ) OR EXISTS (
            SELECT 1 FROM {SCHEMA}.classroom_enrollment_codes WHERE preview_only
          ) OR EXISTS (
            SELECT 1 FROM {SCHEMA}.lesson_progress p
            JOIN {SCHEMA}.schools s ON s.id = p.school_id
            WHERE s.preview_only
          ) THEN
            RAISE EXCEPTION 'Retain synthetic preview records before downgrading';
          END IF;
        END $$;
        """
    )
    for table in LEARNING_TABLES:
        op.execute(
            f"DROP POLICY preview_only_delete_guard ON {SCHEMA}.{table}"
        )
        op.execute(f"ALTER TABLE {SCHEMA}.{table} NO FORCE ROW LEVEL SECURITY")

    op.drop_index("uq_schools_single_synthetic_preview", table_name="schools", schema=SCHEMA)
    op.drop_constraint(
        op.f("ck_schools_synthetic_preview_slug"),
        "schools",
        type_="check",
        schema=SCHEMA,
    )
    op.drop_column("classroom_enrollment_codes", "preview_only", schema=SCHEMA)
    op.drop_column("schools", "preview_only", schema=SCHEMA)
