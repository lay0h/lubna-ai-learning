"""Persist versioned lesson progress and replay-safe activity attempts."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004_t03"
down_revision = "0003_t01"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "lesson_progress",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("lesson", sa.String(64), nullable=False),
        sa.Column("release", sa.String(32), nullable=False),
        sa.Column("scene", sa.String(32), nullable=False),
        sa.Column("revision", sa.BigInteger(), nullable=False),
        sa.Column("completed", sa.Boolean(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_lesson_progress")),
        sa.UniqueConstraint(
            "school_id",
            "membership_id",
            "lesson",
            name=op.f("uq_lesson_progress_school_id_membership_id_lesson"),
        ),
        sa.UniqueConstraint(
            "school_id", "id", name=op.f("uq_lesson_progress_school_id_id")
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "lubna.classroom_memberships.school_id",
                "lubna.classroom_memberships.classroom_id",
                "lubna.classroom_memberships.id",
            ],
            name=op.f("fk_lesson_progress_school_id_classroom_id_membership_id"),
        ),
        schema="lubna",
    )
    op.create_table(
        "activity_attempts",
        sa.Column("progress_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("activity", sa.String(100), nullable=False),
        sa.Column("item", sa.String(64), nullable=False),
        sa.Column("response", JSONB(), nullable=False),
        sa.Column("correct", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint(
            "progress_id", "event_id", name=op.f("pk_activity_attempts")
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "progress_id"],
            ["lubna.lesson_progress.school_id", "lubna.lesson_progress.id"],
            ondelete="CASCADE",
            name=op.f("fk_activity_attempts_school_id_progress_id"),
        ),
        schema="lubna",
    )
    for table in ("lesson_progress", "activity_attempts"):
        op.execute(f"ALTER TABLE lubna.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY curriculum_school_scope ON lubna.{table}
            USING (EXISTS (SELECT 1 FROM lubna.schools
              WHERE id = {table}.school_id
              AND slug = current_setting('lubna.school_slug', true)))
        """)


def downgrade():
    op.drop_table("activity_attempts", schema="lubna")
    op.drop_table("lesson_progress", schema="lubna")
