"""Persist T08 comparisons between completed T07 model runs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0008_t08"
down_revision = "0007_t07"
branch_labels = None
depends_on = None


def upgrade():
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
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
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
        sa.UniqueConstraint("school_id", "membership_id", "id", name="uq_cv_comparison_scope"),
        sa.UniqueConstraint("school_id", "membership_id", "v1_run_id", "v2_run_id"),
        sa.CheckConstraint(
            "change_type IN ('class_balance', 'data_quality_improvement')",
            name="ck_cv_run_comparisons_change_type",
        ),
        sa.CheckConstraint("v1_run_id <> v2_run_id", name="ck_cv_run_comparisons_distinct_runs"),
        schema="lubna",
    )
    op.create_index(
        "ix_cv_comparisons_member_created",
        "cv_run_comparisons",
        ["school_id", "membership_id", "created_at"],
        schema="lubna",
    )
    op.execute("ALTER TABLE lubna.cv_run_comparisons ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY cv_comparison_school_scope ON lubna.cv_run_comparisons
        USING (
            EXISTS (
                SELECT 1 FROM lubna.schools
                WHERE id = cv_run_comparisons.school_id
                  AND slug = current_setting('lubna.school_slug', true)
            )
        )
    """)


def downgrade():
    op.drop_table("cv_run_comparisons", schema="lubna")
