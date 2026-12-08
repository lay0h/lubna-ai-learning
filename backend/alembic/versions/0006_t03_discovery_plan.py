"""Pin short Discovery plans and allow ungraded learning events."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB
from alembic import op

revision = "0006_t03"
down_revision = "0005_t03"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("lesson_progress", sa.Column("visual_plan", JSONB(), nullable=True), schema="lubna")
    op.alter_column("activity_attempts", "correct", existing_type=sa.Boolean(), nullable=True, schema="lubna")


def downgrade():
    # Refuse to discard student evidence during rollback.
    op.execute("""
        DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM lubna.lesson_progress WHERE visual_plan IS NOT NULL) THEN
            RAISE EXCEPTION 'Export and retain visual Discovery records before downgrading';
        END IF;
        END $$;
    """)
    op.alter_column("activity_attempts", "correct", existing_type=sa.Boolean(), nullable=False, schema="lubna")
    op.drop_column("lesson_progress", "visual_plan", schema="lubna")
