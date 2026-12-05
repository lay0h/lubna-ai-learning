"""Student and classroom access foundation

Revision ID: 0001_t01
Revises:
"""

import sqlalchemy as sa
from alembic import op

revision = "0001_t01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA lubna")
    op.execute("REVOKE ALL ON SCHEMA lubna FROM PUBLIC")
    op.create_table(
        "schools",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("slug", sa.String(length=63), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name=op.f("ck_schools_slug_format")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_schools")),
        sa.UniqueConstraint("slug", name=op.f("uq_schools_slug")),
        schema="lubna",
    )
    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=7), nullable=False),
        sa.Column("username", sa.String(length=80), nullable=False),
        sa.Column("username_key", sa.String(length=160, collation="C"), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("password_hash", sa.Text(), nullable=False),
        sa.Column(
            "password_changed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("disabled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "left(password_hash, 10) = '$argon2id$'",
            name=op.f("ck_accounts_password_is_argon2id"),
        ),
        sa.CheckConstraint(
            "role IN ('student', 'teacher')", name=op.f("ck_accounts_role")
        ),
        sa.CheckConstraint(
            "char_length(btrim(username)) > 0 AND char_length(btrim(username_key)) > 0",
            name=op.f("ck_accounts_username_present"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id"], ["lubna.schools.id"], name=op.f("fk_accounts_school_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_accounts")),
        sa.UniqueConstraint(
            "school_id", "id", "role", name=op.f("uq_accounts_school_id_id_role")
        ),
        sa.UniqueConstraint(
            "school_id", "username_key", name=op.f("uq_accounts_school_id_username_key")
        ),
        schema="lubna",
    )
    op.create_table(
        "classrooms",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["school_id"], ["lubna.schools.id"], name=op.f("fk_classrooms_school_id")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classrooms")),
        sa.UniqueConstraint("school_id", "id", name=op.f("uq_classrooms_school_id_id")),
        schema="lubna",
    )
    op.create_table(
        "classroom_enrollment_codes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("code_digest", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > created_at",
            name=op.f("ck_classroom_enrollment_codes_expiry_after_creation"),
        ),
        sa.CheckConstraint(
            "octet_length(code_digest) = 32",
            name=op.f("ck_classroom_enrollment_codes_digest_length"),
        ),
        sa.CheckConstraint(
            "revoked_at >= created_at",
            name=op.f("ck_classroom_enrollment_codes_revocation_after_creation"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id"],
            ["lubna.classrooms.school_id", "lubna.classrooms.id"],
            name=op.f("fk_classroom_enrollment_codes_school_id_classroom_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classroom_enrollment_codes")),
        sa.UniqueConstraint(
            "school_id",
            "classroom_id",
            "id",
            name=op.f("uq_classroom_enrollment_codes_school_id_classroom_id_id"),
        ),
        sa.UniqueConstraint(
            "school_id",
            "code_digest",
            name=op.f("uq_classroom_enrollment_codes_school_id_code_digest"),
        ),
        schema="lubna",
    )
    op.create_table(
        "student_profiles",
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column(
            "role", sa.String(length=7), server_default="student", nullable=False
        ),
        sa.Column(
            "body_color", sa.String(length=7), server_default="#ffffff", nullable=False
        ),
        sa.Column(
            "light_color", sa.String(length=7), server_default="#ffffff", nullable=False
        ),
        sa.Column(
            "eye_color", sa.String(length=7), server_default="#c7cdd6", nullable=False
        ),
        sa.Column(
            "fly_enabled", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("preferred_activity_key", sa.String(length=32), nullable=True),
        sa.Column("onboarding_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "version", sa.BigInteger(), server_default=sa.text("1"), nullable=False
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "body_color ~ '^#[0-9a-f]{6}$' AND light_color ~ '^#[0-9a-f]{6}$' AND eye_color ~ '^#[0-9a-f]{6}$'",
            name=op.f("ck_student_profiles_avatar_colors"),
        ),
        sa.CheckConstraint(
            "preferred_activity_key IN ('hands_on', 'pictures', 'stories', 'challenges')",
            name=op.f("ck_student_profiles_preferred_activity"),
        ),
        sa.CheckConstraint(
            "role = 'student'", name=op.f("ck_student_profiles_student_only")
        ),
        sa.CheckConstraint(
            "version > 0", name=op.f("ck_student_profiles_positive_version")
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id", "role"],
            ["lubna.accounts.school_id", "lubna.accounts.id", "lubna.accounts.role"],
            name=op.f("fk_student_profiles_school_id_student_id_role"),
        ),
        sa.PrimaryKeyConstraint(
            "school_id", "student_id", name=op.f("pk_student_profiles")
        ),
        schema="lubna",
    )
    op.create_table(
        "classroom_memberships",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("classroom_id", sa.Uuid(), nullable=False),
        sa.Column("account_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=7), nullable=False),
        sa.Column("enrollment_code_id", sa.Uuid(), nullable=True),
        sa.Column(
            "joined_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "role = 'student' OR enrollment_code_id IS NULL",
            name=op.f("ck_classroom_memberships_student_code_only"),
        ),
        sa.CheckConstraint(
            "ended_at >= joined_at",
            name=op.f("ck_classroom_memberships_end_after_join"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "account_id", "role"],
            ["lubna.accounts.school_id", "lubna.accounts.id", "lubna.accounts.role"],
            name=op.f("fk_classroom_memberships_school_id_account_id_role"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id", "enrollment_code_id"],
            [
                "lubna.classroom_enrollment_codes.school_id",
                "lubna.classroom_enrollment_codes.classroom_id",
                "lubna.classroom_enrollment_codes.id",
            ],
            name=op.f(
                "fk_classroom_memberships_school_id_classroom_id_enrollment_code_id"
            ),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "classroom_id"],
            ["lubna.classrooms.school_id", "lubna.classrooms.id"],
            name=op.f("fk_classroom_memberships_school_id_classroom_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classroom_memberships")),
        sa.UniqueConstraint(
            "school_id",
            "classroom_id",
            "id",
            name=op.f("uq_classroom_memberships_school_id_classroom_id_id"),
        ),
        sa.UniqueConstraint(
            "school_id", "id", name=op.f("uq_classroom_memberships_school_id_id")
        ),
        schema="lubna",
    )
    op.create_index(
        "ix_classroom_memberships_school_account",
        "classroom_memberships",
        ["school_id", "account_id"],
        unique=False,
        schema="lubna",
    )
    op.create_index(
        "uq_classroom_memberships_active_account_classroom",
        "classroom_memberships",
        ["school_id", "classroom_id", "account_id"],
        unique=True,
        schema="lubna",
        postgresql_where=sa.text("ended_at IS NULL"),
    )
    op.create_index(
        "uq_classroom_memberships_one_active_student",
        "classroom_memberships",
        ["account_id"],
        unique=True,
        schema="lubna",
        postgresql_where=sa.text("role = 'student' AND ended_at IS NULL"),
    )
    op.create_table(
        "student_avatar_accessories",
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("accessory_key", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "accessory_key IN ('glasses', 'crown', 'antenna', 'bowtie', 'star')",
            name=op.f("ck_student_avatar_accessories_accessory_key"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["lubna.student_profiles.school_id", "lubna.student_profiles.student_id"],
            name=op.f("fk_student_avatar_accessories_school_id_student_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "school_id",
            "student_id",
            "accessory_key",
            name=op.f("pk_student_avatar_accessories"),
        ),
        schema="lubna",
    )
    op.create_table(
        "student_interests",
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("student_id", sa.Uuid(), nullable=False),
        sa.Column("interest_key", sa.String(length=32), nullable=False),
        sa.CheckConstraint(
            "interest_key IN ('art_design', 'science', 'nature', 'space', 'robotics', 'stories', 'sports', 'puzzles')",
            name=op.f("ck_student_interests_interest_key"),
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["lubna.student_profiles.school_id", "lubna.student_profiles.student_id"],
            name=op.f("fk_student_interests_school_id_student_id"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "school_id", "student_id", "interest_key", name=op.f("pk_student_interests")
        ),
        schema="lubna",
    )
    op.create_table(
        "sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("school_id", sa.Uuid(), nullable=False),
        sa.Column("membership_id", sa.Uuid(), nullable=False),
        sa.Column("token_digest", sa.LargeBinary(), nullable=False),
        sa.Column(
            "issued_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "expires_at > issued_at", name=op.f("ck_sessions_expiry_after_issue")
        ),
        sa.CheckConstraint(
            "octet_length(token_digest) = 32", name=op.f("ck_sessions_digest_length")
        ),
        sa.CheckConstraint(
            "revoked_at >= issued_at", name=op.f("ck_sessions_revocation_after_issue")
        ),
        sa.ForeignKeyConstraint(
            ["school_id", "membership_id"],
            ["lubna.classroom_memberships.school_id", "lubna.classroom_memberships.id"],
            name=op.f("fk_sessions_school_id_membership_id"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_sessions")),
        sa.UniqueConstraint("token_digest", name=op.f("uq_sessions_token_digest")),
        schema="lubna",
    )
    op.create_index(
        "ix_sessions_expires_at",
        "sessions",
        ["expires_at"],
        unique=False,
        schema="lubna",
    )
    op.create_index(
        "ix_sessions_school_membership",
        "sessions",
        ["school_id", "membership_id"],
        unique=False,
        schema="lubna",
    )


def downgrade() -> None:
    op.drop_table("sessions", schema="lubna")
    op.drop_table("student_interests", schema="lubna")
    op.drop_table("student_avatar_accessories", schema="lubna")
    op.drop_table("classroom_memberships", schema="lubna")
    op.drop_table("student_profiles", schema="lubna")
    op.drop_table("classroom_enrollment_codes", schema="lubna")
    op.drop_table("classrooms", schema="lubna")
    op.drop_table("accounts", schema="lubna")
    op.drop_table("schools", schema="lubna")
    op.execute("DROP SCHEMA lubna")
