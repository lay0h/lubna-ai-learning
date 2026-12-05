"""Add visor colors and expand the T01 accessory catalog."""

import sqlalchemy as sa
from alembic import op

revision = "0003_t01"
down_revision = "0002_t01"
branch_labels = None
depends_on = None

SCHEMA = "lubna"
ACCESSORIES = "student_avatar_accessories"
PROFILES = "student_profiles"
ACCESSORY_CONSTRAINT = "ck_student_avatar_accessories_accessory_key"
VISOR_CONSTRAINT = "ck_student_profiles_visor_color"
LEGACY_KEYS = "'glasses', 'crown', 'antenna', 'bowtie', 'star'"
NEW_KEYS = "'flower', 'heart', 'leaf', 'headband', 'moon'"


def _set_accessory_constraint(keys: str) -> None:
    op.drop_constraint(op.f(ACCESSORY_CONSTRAINT), ACCESSORIES, schema=SCHEMA)
    op.create_check_constraint(
        op.f(ACCESSORY_CONSTRAINT),
        ACCESSORIES,
        f"accessory_key IN ({keys})",
        schema=SCHEMA,
    )


def upgrade() -> None:
    op.add_column(
        PROFILES,
        sa.Column(
            "visor_color", sa.String(7), server_default="#252039", nullable=False
        ),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        op.f(VISOR_CONSTRAINT),
        PROFILES,
        "visor_color ~ '^#[0-9a-f]{6}$'",
        schema=SCHEMA,
    )
    _set_accessory_constraint(f"{LEGACY_KEYS}, {NEW_KEYS}")


def downgrade() -> None:
    _set_accessory_constraint(LEGACY_KEYS)
    op.drop_constraint(op.f(VISOR_CONSTRAINT), PROFILES, schema=SCHEMA)
    op.drop_column(PROFILES, "visor_color", schema=SCHEMA)
