"""Permit CV activity only in the dedicated, teacher-gated team test school."""

from alembic import op

revision = "0012_t18"
down_revision = "0011_t16"
branch_labels = None
depends_on = None

TABLES = ("cv_training_runs", "cv_run_comparisons")


def upgrade():
    for table in TABLES:
        op.execute(f"""
            CREATE POLICY cv_student_team_scope ON lubna.{table}
            USING (
                starts_with(current_database(), 'lubna_preview_team_')
                AND current_setting('lubna.team_testing', true) = 'true'
                AND current_setting('lubna.preview_mode', true) = 'false'
                AND current_setting('lubna.school_slug', true) = 'synthetic-team-testing'
                AND {table}.membership_id::text = current_setting('lubna.cv_membership', true)
                AND EXISTS (
                    SELECT 1 FROM lubna.classroom_memberships AS m
                    JOIN lubna.schools AS s ON s.id = m.school_id
                    WHERE m.id = {table}.membership_id AND m.school_id = {table}.school_id
                      AND m.classroom_id = {table}.classroom_id
                      AND m.role = 'student' AND m.ended_at IS NULL
                      AND NOT s.preview_only AND s.slug = 'synthetic-team-testing'
                      AND s.disabled_at IS NULL
                )
            )
        """)


def downgrade():
    for table in TABLES:
        op.execute(f"DROP POLICY cv_student_team_scope ON lubna.{table}")
