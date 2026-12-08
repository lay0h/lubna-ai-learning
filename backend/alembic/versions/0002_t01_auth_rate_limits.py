"""Add durable T01 authentication rate buckets."""

import sqlalchemy as sa
from alembic import op

revision = "0002_t01"
down_revision = "0001_t01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_rate_buckets",
        sa.Column("bucket_key", sa.LargeBinary(), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("bucket_key", name=op.f("pk_auth_rate_buckets")),
        sa.CheckConstraint(
            "octet_length(bucket_key) = 32",
            name=op.f("ck_auth_rate_buckets_digest_length"),
        ),
        sa.CheckConstraint(
            "attempts > 0", name=op.f("ck_auth_rate_buckets_positive_attempts")
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_auth_rate_buckets_window_started_at",
        "auth_rate_buckets",
        ["window_started_at"],
        schema="lubna",
    )


def downgrade() -> None:
    op.drop_table("auth_rate_buckets", schema="lubna")
