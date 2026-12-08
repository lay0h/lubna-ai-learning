"""Persist explicit hint events and reconcile legacy RGB practice flags."""

import sqlalchemy as sa
from alembic import op

revision = "0005_t03"
down_revision = "0004_t03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "activity_hints",
        sa.Column("progress_id", sa.Uuid(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("item", sa.String(64), nullable=False),
        sa.Column("hint_index", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("progress_id", "event_id"),
        sa.UniqueConstraint("progress_id", "item", "hint_index"),
        sa.ForeignKeyConstraint(
            ["school_id", "progress_id"],
            ["lubna.lesson_progress.school_id", "lubna.lesson_progress.id"],
            ondelete="CASCADE",
        ),
        schema="lubna",
    )
    op.execute("ALTER TABLE lubna.activity_hints ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY curriculum_school_scope ON lubna.activity_hints
        USING (EXISTS (SELECT 1 FROM lubna.schools
          WHERE id = activity_hints.school_id
          AND slug = current_setting('lubna.school_slug', true)))
    """)
    op.execute("""
        UPDATE lubna.lesson_progress SET completed = false, revision = revision + 1
        WHERE lesson = 'how-ai-sees' AND release = '1.0.0' AND completed
    """)


def downgrade():
    op.execute("""
        UPDATE lubna.lesson_progress AS p SET completed = true, revision = revision + 1
        WHERE p.lesson = 'how-ai-sees' AND p.release = '1.0.0' AND NOT p.completed
          AND (SELECT count(DISTINCT a.item) FROM lubna.activity_attempts AS a
               WHERE a.progress_id = p.id AND a.correct
                 AND a.item IN ('mix-yellow', 'mix-cyan', 'mix-white')) = 3
    """)
    op.drop_table("activity_hints", schema="lubna")
