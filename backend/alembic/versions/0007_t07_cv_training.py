"""Persist classroom-scoped T07 CV training runs."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0007_t07"
down_revision = "0006_t15"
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
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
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
    op.execute("ALTER TABLE lubna.cv_training_runs ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY cv_training_school_scope ON lubna.cv_training_runs
        USING (
            EXISTS (
                SELECT 1 FROM lubna.schools
                WHERE id = cv_training_runs.school_id
                  AND slug = current_setting('lubna.school_slug', true)
            )
        )
    """)


def downgrade():
    op.drop_table("cv_training_runs", schema="lubna")
