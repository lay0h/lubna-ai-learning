"""Store scoped immutable micro-challenges and replay-safe student events."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0006_t15"
down_revision = "0005_t03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "micro_assignments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("skill_id", sa.String(64), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("previous_id", sa.Uuid(), nullable=True),
        sa.Column("content", JSONB(), nullable=False),
        sa.Column("scoring", JSONB(), nullable=False),
        sa.Column("provenance", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "lubna.classroom_memberships.school_id",
                "lubna.classroom_memberships.classroom_id",
                "lubna.classroom_memberships.id",
            ],
        ),
        sa.UniqueConstraint(
            "school_id", "membership_id", "id", name="uq_micro_assignment_scope"
        ),
        sa.UniqueConstraint(
            "school_id",
            "membership_id",
            "fingerprint",
            name="uq_micro_assignment_fresh",
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_micro_assignment_profile",
        "micro_assignments",
        ["school_id", "membership_id", "skill_id", "created_at"],
        schema="lubna",
    )
    op.create_table(
        "micro_events",
        sa.Column("school_id", sa.Uuid(), primary_key=True),
        sa.Column("membership_id", sa.Uuid(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), primary_key=True),
        sa.Column("assignment_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("request", JSONB(), nullable=False),
        sa.Column("outcome", JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["school_id", "membership_id", "assignment_id"],
            [
                "lubna.micro_assignments.school_id",
                "lubna.micro_assignments.membership_id",
                "lubna.micro_assignments.id",
            ],
            ondelete="CASCADE",
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_micro_event_assignment",
        "micro_events",
        ["assignment_id", "created_at"],
        schema="lubna",
    )
    for table in ("micro_assignments", "micro_events"):
        op.execute(f"ALTER TABLE lubna.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"""
            CREATE POLICY micro_school_scope ON lubna.{table}
            USING (EXISTS (SELECT 1 FROM lubna.schools
              WHERE id = {table}.school_id AND slug = current_setting('lubna.school_slug', true)))
        """)


def downgrade():
    op.drop_table("micro_events", schema="lubna")
    op.drop_table("micro_assignments", schema="lubna")
