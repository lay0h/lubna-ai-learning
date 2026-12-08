"""Store scoped immutable micro-challenges and replay-safe student events."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0010_t15"
down_revision = "0009_t07_t08"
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
        op.execute(f"ALTER TABLE lubna.{table} FORCE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON lubna.{table} FROM PUBLIC")

    op.execute("""
        CREATE POLICY micro_student_assignment ON lubna.micro_assignments
        USING (
            membership_id::text = current_setting('lubna.adaptive_membership', true)
            AND EXISTS (
                SELECT 1 FROM lubna.classroom_memberships AS m
                JOIN lubna.schools AS s ON s.id = m.school_id
                WHERE m.id = micro_assignments.membership_id
                  AND m.school_id = micro_assignments.school_id
                  AND m.classroom_id = micro_assignments.classroom_id
                  AND m.role = 'student' AND m.ended_at IS NULL
                  AND s.slug = current_setting('lubna.school_slug', true)
                  AND NOT s.preview_only AND s.disabled_at IS NULL
            )
        )
    """)
    op.execute("""
        CREATE POLICY micro_teacher_assignment ON lubna.micro_assignments FOR SELECT
        USING (
            classroom_id::text = current_setting('lubna.teacher_classroom', true)
            AND EXISTS (
                SELECT 1 FROM lubna.classroom_memberships AS m
                JOIN lubna.schools AS s ON s.id = m.school_id
                WHERE m.id::text = current_setting('lubna.teacher_membership', true)
                  AND m.school_id = micro_assignments.school_id
                  AND m.classroom_id = micro_assignments.classroom_id
                  AND m.role = 'teacher' AND m.ended_at IS NULL
                  AND s.slug = current_setting('lubna.school_slug', true)
                  AND NOT s.preview_only AND s.disabled_at IS NULL
            )
        )
    """)
    op.execute("""
        CREATE POLICY micro_event_read ON lubna.micro_events FOR SELECT
        USING (EXISTS (
            SELECT 1 FROM lubna.micro_assignments AS a
            WHERE a.id = micro_events.assignment_id
              AND a.school_id = micro_events.school_id
              AND a.membership_id = micro_events.membership_id
        ))
    """)
    op.execute("""
        CREATE POLICY micro_event_insert ON lubna.micro_events FOR INSERT
        WITH CHECK (
            membership_id::text = current_setting('lubna.adaptive_membership', true)
            AND EXISTS (
                SELECT 1 FROM lubna.micro_assignments AS a
                WHERE a.id = micro_events.assignment_id
                  AND a.school_id = micro_events.school_id
                  AND a.membership_id = micro_events.membership_id
            )
        )
    """)
    op.create_check_constraint(
        op.f("ck_micro_events_kind"),
        "micro_events",
        "kind IN ('attempt', 'hint', 'reflection')",
        schema="lubna",
    )
    op.execute("""
        CREATE POLICY adaptive_student_bounds ON lubna.teacher_events FOR SELECT
        USING (
            kind = 'bounds-set'
            AND EXISTS (
                SELECT 1 FROM lubna.classroom_memberships AS m
                JOIN lubna.schools AS s ON s.id = m.school_id
                WHERE m.id::text = current_setting('lubna.adaptive_membership', true)
                  AND m.school_id = teacher_events.school_id
                  AND m.classroom_id = teacher_events.classroom_id
                  AND m.role = 'student' AND m.ended_at IS NULL
                  AND s.slug = current_setting('lubna.school_slug', true)
                  AND NOT s.preview_only AND s.disabled_at IS NULL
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
                    'GRANT SELECT, INSERT ON lubna.micro_assignments, lubna.micro_events TO %I',
                    runtime
                );
            END LOOP;
        END $$;
    """)


def downgrade():
    op.execute("DROP POLICY adaptive_student_bounds ON lubna.teacher_events")
    op.drop_table("micro_events", schema="lubna")
    op.drop_table("micro_assignments", schema="lubna")
