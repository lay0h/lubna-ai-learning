"""Store classroom controls as immutable, row-scoped events."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008_t16"
down_revision = "0007_t03"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "teacher_events",
        sa.Column("sequence", sa.BigInteger(), sa.Identity(), nullable=False),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("actor_membership_id", sa.Uuid()),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("sequence", name=op.f("pk_teacher_events")),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id"],
            ["lubna.classrooms.school_id", "lubna.classrooms.id"],
            name=op.f("fk_teacher_events_school_id_classroom_id"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "actor_membership_id"],
            [
                "lubna.classroom_memberships.school_id",
                "lubna.classroom_memberships.classroom_id",
                "lubna.classroom_memberships.id",
            ],
            name=op.f("fk_teacher_events_school_id_classroom_id_actor_membership_id"),
        ),
        sa.UniqueConstraint(
            "school_id",
            "classroom_id",
            "event_id",
            name=op.f("uq_teacher_events_school_id_classroom_id_event_id"),
        ),
        sa.CheckConstraint(
            "kind IN ('bounds-set', 'lesson-assigned', 'approval-requested', 'approval-approved', 'approval-rejected')",
            name=op.f("ck_teacher_events_event_kind"),
        ),
        sa.CheckConstraint(
            "(actor_membership_id IS NULL) = (kind = 'approval-requested')",
            name=op.f("ck_teacher_events_event_actor"),
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_teacher_events_classroom_order",
        "teacher_events",
        ["school_id", "classroom_id", "sequence"],
        schema="lubna",
    )
    op.execute("ALTER TABLE lubna.teacher_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE lubna.teacher_events FORCE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY teacher_classroom_scope ON lubna.teacher_events
        FOR ALL
        USING (
            classroom_id::text = current_setting('lubna.teacher_classroom', true)
            AND EXISTS (
                SELECT 1 FROM lubna.classroom_memberships AS member
                JOIN lubna.schools AS school ON school.id = member.school_id
                WHERE member.id::text = current_setting('lubna.teacher_membership', true)
                  AND member.classroom_id = teacher_events.classroom_id
                  AND member.school_id = teacher_events.school_id
                  AND member.role = 'teacher'
                  AND member.ended_at IS NULL
                  AND school.slug = current_setting('lubna.school_slug', true)
                  AND NOT school.preview_only
            )
        )
    """)
    op.execute("""
        CREATE POLICY authenticated_teacher_writes ON lubna.teacher_events
        AS RESTRICTIVE FOR INSERT
        WITH CHECK (
            actor_membership_id::text = current_setting('lubna.teacher_membership', true)
        )
    """)
    # Use the role already granted the application's scoped persistence rights
    # by 0007. Grant no UPDATE, DELETE, schema or role-management permissions.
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
                    'GRANT SELECT, INSERT ON lubna.teacher_events TO %I', runtime
                );
                EXECUTE format(
                    'GRANT USAGE ON SEQUENCE lubna.teacher_events_sequence_seq TO %I', runtime
                );
            END LOOP;
        END $$;
    """)


def downgrade():
    op.drop_table("teacher_events", schema="lubna")
