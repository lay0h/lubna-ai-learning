"""Add membership-scoped world transitions to the existing T16 ledger."""

from alembic import op

revision = "0011_t16"
down_revision = "0010_t15"
branch_labels = None
depends_on = None

STUDENT_SCOPE = """
    payload->>'scope' = 'world'
    AND payload->>'student_id' = current_setting('lubna.progression_membership', true)
    AND EXISTS (
        SELECT 1
        FROM lubna.classroom_memberships AS member
        JOIN lubna.schools AS school ON school.id = member.school_id
        WHERE member.id::text = payload->>'student_id'
          AND member.school_id = teacher_events.school_id
          AND member.classroom_id = teacher_events.classroom_id
          AND member.role = 'student' AND member.ended_at IS NULL
          AND school.slug = current_setting('lubna.school_slug', true)
          AND NOT school.preview_only AND school.disabled_at IS NULL
    )
"""
STUDENT_REQUEST = f"""
    kind = 'approval-requested' AND actor_membership_id IS NULL AND ({STUDENT_SCOPE})
"""


def upgrade():
    op.execute("""
        ALTER TABLE lubna.teacher_events ADD CONSTRAINT ck_teacher_events_world_payload CHECK (
            (payload->>'scope') IS DISTINCT FROM 'world'
            OR (
                kind IN ('approval-requested', 'approval-approved', 'approval-rejected')
                AND COALESCE(payload->>'student_id', '') <> ''
                AND COALESCE(payload->>'from_world', '') <> ''
                AND COALESCE(payload->>'to_world', '') <> ''
                AND payload->>'from_world' <> payload->>'to_world'
                AND (kind = 'approval-requested' OR COALESCE(payload->>'approval_id', '') <> '')
            )
        )
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_teacher_world_request ON lubna.teacher_events
            (school_id, classroom_id, (payload->>'student_id'), (payload->>'to_world'))
            WHERE kind = 'approval-requested' AND payload->>'scope' = 'world'
    """)
    op.execute("""
        CREATE UNIQUE INDEX uq_teacher_world_decision ON lubna.teacher_events
            (school_id, classroom_id, (payload->>'approval_id'))
            WHERE kind IN ('approval-approved', 'approval-rejected') AND payload->>'scope' = 'world'
    """)
    op.execute(f"""
        CREATE POLICY student_world_event_read ON lubna.teacher_events FOR SELECT
        USING ({STUDENT_SCOPE})
    """)
    op.execute(f"""
        CREATE POLICY student_world_request_write ON lubna.teacher_events FOR INSERT
        WITH CHECK ({STUDENT_REQUEST})
    """)
    op.execute(f"""
        ALTER POLICY authenticated_teacher_writes ON lubna.teacher_events
        WITH CHECK (
            actor_membership_id::text = current_setting('lubna.teacher_membership', true)
            OR ({STUDENT_REQUEST})
        )
    """)


def downgrade():
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM lubna.teacher_events WHERE payload->>'scope' = 'world') THEN
                RAISE EXCEPTION 'World approvals exist. Preserve their history before a downgrade.';
            END IF;
        END $$;
    """)
    op.execute("""
        ALTER POLICY authenticated_teacher_writes ON lubna.teacher_events
        WITH CHECK (
            actor_membership_id::text = current_setting('lubna.teacher_membership', true)
        )
    """)
    op.execute("DROP POLICY student_world_request_write ON lubna.teacher_events")
    op.execute("DROP POLICY student_world_event_read ON lubna.teacher_events")
    op.execute("DROP INDEX lubna.uq_teacher_world_decision")
    op.execute("DROP INDEX lubna.uq_teacher_world_request")
    op.execute("ALTER TABLE lubna.teacher_events DROP CONSTRAINT ck_teacher_events_world_payload")
