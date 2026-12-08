"""Permit existing CV activities in the isolated HTTPS team classroom."""

from alembic import op

revision = "0013_t18"
down_revision = "0012_t18"
branch_labels = None
depends_on = None

TABLES = ("cv_training_runs", "cv_run_comparisons")


def upgrade():
    op.execute("""
        DO $$
        DECLARE
            runtime name;
            roles integer;
            cv_table name;
        BEGIN
            SELECT min(role.rolname::text)::name, count(*) INTO runtime, roles
            FROM pg_catalog.pg_policy AS policy
            JOIN pg_catalog.pg_roles AS role ON role.oid = ANY (policy.polroles)
            WHERE policy.polrelid = 'lubna.lesson_progress'::regclass
              AND policy.polname = 'preview_only_delete_guard'
              AND NOT (role.rolsuper OR role.rolbypassrls OR role.rolcreaterole OR role.rolcreatedb)
              AND NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_auth_members WHERE member = role.oid
              )
              AND NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_namespace
                  WHERE nspname = 'lubna' AND nspowner = role.oid
              )
              AND NOT EXISTS (
                  SELECT 1 FROM pg_catalog.pg_class
                  JOIN pg_catalog.pg_namespace ON pg_namespace.oid = relnamespace
                  WHERE nspname = 'lubna' AND relowner = role.oid
              );
            IF roles <> 1 THEN
                RAISE EXCEPTION 'Expected one existing restricted LABNA runtime role';
            END IF;

            FOREACH cv_table IN ARRAY ARRAY['cv_training_runs', 'cv_run_comparisons']::name[] LOOP
                EXECUTE format($policy$
                    CREATE POLICY cv_student_hosted_team_scope ON lubna.%1$I TO %2$I
                    USING (
                        current_setting('lubna.hosted_team_testing', true) = 'true'
                        AND current_setting('lubna.team_testing', true) = 'false'
                        AND current_setting('lubna.preview_mode', true) = 'false'
                        AND current_setting('lubna.school_slug', true) = 'synthetic-render'
                        AND %1$I.membership_id::text = current_setting('lubna.cv_membership', true)
                        AND EXISTS (
                            SELECT 1 FROM lubna.classroom_memberships AS m
                            JOIN lubna.schools AS s ON s.id = m.school_id
                            JOIN lubna.accounts AS a ON a.id = m.account_id AND a.school_id = m.school_id
                            WHERE m.id = %1$I.membership_id AND m.school_id = %1$I.school_id
                              AND m.classroom_id = %1$I.classroom_id
                              AND m.role = 'student' AND m.ended_at IS NULL
                              AND a.role = 'student' AND a.disabled_at IS NULL
                              AND s.slug = 'synthetic-render' AND s.display_name = 'Synthetic school'
                              AND NOT s.preview_only AND s.disabled_at IS NULL
                        )
                    )
                $policy$, cv_table, runtime);
            END LOOP;
        END
        $$;
    """)


def downgrade():
    for table in TABLES:
        op.execute(f"DROP POLICY cv_student_hosted_team_scope ON lubna.{table}")
