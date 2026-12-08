"""Add the original T07/T08 run provenance to the unified preview chain."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0009_t07_t08"
down_revision = "0008_t16"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "cv_training_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.String(64), nullable=False),
        sa.Column("dataset_version", sa.String(32), nullable=False),
        sa.Column("manifest_sha256", sa.String(64), nullable=False),
        sa.Column("category_id", sa.String(32), nullable=False),
        sa.Column("selected_asset_ids", JSONB(), nullable=False),
        sa.Column("split_hashes", JSONB(), nullable=False),
        sa.Column("model_id", sa.String(128), nullable=True),
        sa.Column("model_sha256", sa.String(64), nullable=True),
        sa.Column("artifact_path", sa.Text(), nullable=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("stage", sa.String(32), nullable=False),
        sa.Column("progress", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("result", JSONB(), nullable=True),
        sa.Column("error", JSONB(), nullable=True),
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "lubna.classroom_memberships.school_id",
                "lubna.classroom_memberships.classroom_id",
                "lubna.classroom_memberships.id",
            ],
        ),
        sa.UniqueConstraint(
            "school_id", "membership_id", "id", name="uq_cv_training_run_scope"
        ),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'cancelled', 'failed')",
            name="ck_cv_training_runs_status",
        ),
        sa.CheckConstraint(
            "progress >= 0 AND progress <= 100",
            name="ck_cv_training_runs_progress_range",
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_cv_training_runs_member_created",
        "cv_training_runs",
        ["school_id", "membership_id", "created_at"],
        schema="lubna",
    )
    op.create_table(
        "cv_run_comparisons",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("v1_run_id", sa.Uuid(), nullable=False),
        sa.Column("v2_run_id", sa.Uuid(), nullable=False),
        sa.Column("change_type", sa.String(32), nullable=False),
        sa.Column("rationale", sa.String(500), nullable=False),
        sa.Column("comparison", JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "lubna.classroom_memberships.school_id",
                "lubna.classroom_memberships.classroom_id",
                "lubna.classroom_memberships.id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "membership_id", "v1_run_id"],
            [
                "lubna.cv_training_runs.school_id",
                "lubna.cv_training_runs.membership_id",
                "lubna.cv_training_runs.id",
            ],
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "membership_id", "v2_run_id"],
            [
                "lubna.cv_training_runs.school_id",
                "lubna.cv_training_runs.membership_id",
                "lubna.cv_training_runs.id",
            ],
        ),
        sa.UniqueConstraint(
            "school_id", "membership_id", "id", name="uq_cv_comparison_scope"
        ),
        sa.UniqueConstraint("school_id", "membership_id", "v1_run_id", "v2_run_id"),
        sa.CheckConstraint(
            "change_type IN ('class_balance', 'data_quality_improvement')",
            name="ck_cv_run_comparisons_change_type",
        ),
        sa.CheckConstraint(
            "v1_run_id <> v2_run_id", name="ck_cv_run_comparisons_distinct_runs"
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_cv_comparisons_member_created",
        "cv_run_comparisons",
        ["school_id", "membership_id", "created_at"],
        schema="lubna",
    )
    op.add_column(
        "cv_training_runs",
        sa.Column(
            "selection_mode",
            sa.String(32),
            nullable=False,
            server_default="balanced",
        ),
        schema="lubna",
    )
    op.create_check_constraint(
        "selection_mode",
        "cv_training_runs",
        "selection_mode IN ('balanced', 'class_balance_experiment')",
        schema="lubna",
    )

    for table in ("cv_training_runs", "cv_run_comparisons"):
        op.execute(f"ALTER TABLE lubna.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"ALTER TABLE lubna.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON lubna.{table} FROM PUBLIC")
        op.execute(f"""
            CREATE POLICY cv_student_preview_scope ON lubna.{table}
            USING (
                current_setting('lubna.preview_mode', true) = 'true'
                AND current_setting('lubna.school_slug', true) = 'synthetic-preview'
                AND {table}.membership_id::text = current_setting('lubna.cv_membership', true)
                AND EXISTS (
                    SELECT 1 FROM lubna.classroom_memberships AS m
                    JOIN lubna.schools AS s ON s.id = m.school_id
                    WHERE m.id = {table}.membership_id AND m.school_id = {table}.school_id
                      AND m.classroom_id = {table}.classroom_id
                      AND m.role = 'student' AND m.ended_at IS NULL
                      AND s.preview_only AND s.slug = 'synthetic-preview'
                      AND s.disabled_at IS NULL
                )
            )
        """)
    op.execute("""
        DO $$
        DECLARE runtime name;
        BEGIN
            FOR runtime IN
                SELECT role.rolname FROM pg_catalog.pg_roles AS role
                JOIN pg_catalog.pg_policy AS policy ON role.oid = ANY(policy.polroles)
                WHERE policy.polrelid = 'lubna.lesson_progress'::regclass
                  AND policy.polname = 'preview_only_delete_guard'
                  AND NOT role.rolsuper AND NOT role.rolbypassrls
            LOOP
                EXECUTE format(
                    'GRANT SELECT, INSERT ON lubna.cv_training_runs, lubna.cv_run_comparisons TO %I',
                    runtime
                );
                EXECUTE format(
                    'GRANT UPDATE (model_id, model_sha256, artifact_path, status, stage, progress, '
                    'result, error, cancel_requested_at, started_at, completed_at, updated_at) '
                    'ON lubna.cv_training_runs TO %I', runtime
                );
            END LOOP;
        END $$;
    """)


def downgrade():
    op.execute("""
        DO $$ BEGIN
            IF EXISTS (SELECT 1 FROM lubna.cv_training_runs)
                OR EXISTS (SELECT 1 FROM lubna.cv_run_comparisons)
            THEN
                RAISE EXCEPTION 'Retain the CV runs and comparisons before downgrading';
            END IF;
        END $$;
    """)
    op.drop_table("cv_run_comparisons", schema="lubna")
    op.drop_table("cv_training_runs", schema="lubna")
