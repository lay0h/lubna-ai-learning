"""Persist the opt-in T08 class-balance experiment mode."""

import sqlalchemy as sa
from alembic import op

revision = "0009_t08_class_balance"
down_revision = "0008_t08"
branch_labels = None
depends_on = None


def upgrade():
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
        "ck_cv_training_runs_selection_mode",
        "cv_training_runs",
        "selection_mode IN ('balanced', 'class_balance_experiment')",
        schema="lubna",
    )


def downgrade():
    op.drop_constraint(
        "ck_cv_training_runs_selection_mode",
        "cv_training_runs",
        schema="lubna",
        type_="check",
    )
    op.drop_column("cv_training_runs", "selection_mode", schema="lubna")
