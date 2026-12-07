from datetime import datetime
from typing import ClassVar
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
    text,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "lubna"
PREVIEW_SCHOOL_SLUG = "synthetic-preview"


class Base(DeclarativeBase):
    metadata = MetaData(
        schema=SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        },
    )

    type_annotation_map: ClassVar[dict[type, DateTime]] = {
        datetime: DateTime(timezone=True)
    }


class School(Base):
    __tablename__ = "schools"
    __table_args__ = (
        CheckConstraint("slug ~ '^[a-z0-9]+(-[a-z0-9]+)*$'", name="slug_format"),
        CheckConstraint(
            "preview_only = (slug = 'synthetic-preview')",
            name="synthetic_preview_slug",
        ),
        Index(
            "uq_schools_single_synthetic_preview",
            "preview_only",
            unique=True,
            postgresql_where=text("preview_only"),
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(63), unique=True)
    display_name: Mapped[str] = mapped_column(String(120))
    preview_only: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    disabled_at: Mapped[datetime | None]


class Account(Base):
    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("school_id", "id", "role"),
        UniqueConstraint("school_id", "username_key"),
        CheckConstraint("role IN ('student', 'teacher')", name="role"),
        CheckConstraint(
            "char_length(btrim(username)) > 0 AND char_length(btrim(username_key)) > 0",
            name="username_present",
        ),
        CheckConstraint(
            "left(password_hash, 10) = '$argon2id$'", name="password_is_argon2id"
        ),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    school_id: Mapped[UUID] = mapped_column(ForeignKey("schools.id"))
    role: Mapped[str] = mapped_column(String(7))
    username: Mapped[str] = mapped_column(String(80))
    username_key: Mapped[str] = mapped_column(String(160, collation="C"))
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str] = mapped_column(Text, deferred=True)
    password_changed_at: Mapped[datetime] = mapped_column(server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    disabled_at: Mapped[datetime | None]


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (UniqueConstraint("school_id", "id"),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    school_id: Mapped[UUID] = mapped_column(ForeignKey("schools.id"))
    display_name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    archived_at: Mapped[datetime | None]


class EnrollmentCode(Base):
    __tablename__ = "classroom_enrollment_codes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id"], ["classrooms.school_id", "classrooms.id"]
        ),
        UniqueConstraint("school_id", "classroom_id", "id"),
        UniqueConstraint("school_id", "code_digest"),
        CheckConstraint("octet_length(code_digest) = 32", name="digest_length"),
        CheckConstraint("expires_at > created_at", name="expiry_after_creation"),
        CheckConstraint("revoked_at >= created_at", name="revocation_after_creation"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    code_digest: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    preview_only: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class ClassroomMembership(Base):
    __tablename__ = "classroom_memberships"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id"], ["classrooms.school_id", "classrooms.id"]
        ),
        ForeignKeyConstraint(
            ["school_id", "account_id", "role"],
            ["accounts.school_id", "accounts.id", "accounts.role"],
        ),
        ForeignKeyConstraint(
            ["school_id", "classroom_id", "enrollment_code_id"],
            [
                "classroom_enrollment_codes.school_id",
                "classroom_enrollment_codes.classroom_id",
                "classroom_enrollment_codes.id",
            ],
        ),
        UniqueConstraint("school_id", "id"),
        UniqueConstraint("school_id", "classroom_id", "id"),
        CheckConstraint(
            "role = 'student' OR enrollment_code_id IS NULL", name="student_code_only"
        ),
        CheckConstraint("ended_at >= joined_at", name="end_after_join"),
        Index(
            "uq_classroom_memberships_active_account_classroom",
            "school_id",
            "classroom_id",
            "account_id",
            unique=True,
            postgresql_where=text("ended_at IS NULL"),
        ),
        Index(
            "uq_classroom_memberships_one_active_student",
            "account_id",
            unique=True,
            postgresql_where=text("role = 'student' AND ended_at IS NULL"),
        ),
        Index("ix_classroom_memberships_school_account", "school_id", "account_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    account_id: Mapped[UUID]
    role: Mapped[str] = mapped_column(String(7))
    enrollment_code_id: Mapped[UUID | None]
    joined_at: Mapped[datetime] = mapped_column(server_default=func.now())
    ended_at: Mapped[datetime | None]


class AuthSession(Base):
    __tablename__ = "sessions"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "membership_id"],
            ["classroom_memberships.school_id", "classroom_memberships.id"],
        ),
        CheckConstraint("octet_length(token_digest) = 32", name="digest_length"),
        CheckConstraint("expires_at > issued_at", name="expiry_after_issue"),
        CheckConstraint("revoked_at >= issued_at", name="revocation_after_issue"),
        Index("ix_sessions_school_membership", "school_id", "membership_id"),
        Index("ix_sessions_expires_at", "expires_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    school_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    token_digest: Mapped[bytes] = mapped_column(LargeBinary, unique=True, deferred=True)
    issued_at: Mapped[datetime] = mapped_column(server_default=func.now())
    expires_at: Mapped[datetime]
    revoked_at: Mapped[datetime | None]


class StudentProfile(Base):
    __tablename__ = "student_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "student_id", "role"],
            ["accounts.school_id", "accounts.id", "accounts.role"],
        ),
        CheckConstraint("role = 'student'", name="student_only"),
        CheckConstraint(
            "body_color ~ '^#[0-9a-f]{6}$' AND light_color ~ '^#[0-9a-f]{6}$' "
            "AND eye_color ~ '^#[0-9a-f]{6}$'",
            name="avatar_colors",
        ),
        CheckConstraint(
            "preferred_activity_key IN ('hands_on', 'pictures', 'stories', 'challenges')",
            name="preferred_activity",
        ),
        CheckConstraint("visor_color ~ '^#[0-9a-f]{6}$'", name="visor_color"),
        CheckConstraint("version > 0", name="positive_version"),
    )

    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    role: Mapped[str] = mapped_column(String(7), server_default="student")
    body_color: Mapped[str] = mapped_column(String(7), server_default="#ffffff")
    light_color: Mapped[str] = mapped_column(String(7), server_default="#ffffff")
    eye_color: Mapped[str] = mapped_column(String(7), server_default="#c7cdd6")
    visor_color: Mapped[str] = mapped_column(String(7), server_default="#252039")
    fly_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    preferred_activity_key: Mapped[str | None] = mapped_column(String(32))
    onboarding_completed_at: Mapped[datetime | None]
    version: Mapped[int] = mapped_column(BigInteger, server_default=text("1"))
    updated_at: Mapped[datetime] = mapped_column(
        server_default=func.now(), onupdate=func.now()
    )


class StudentAvatarAccessory(Base):
    __tablename__ = "student_avatar_accessories"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["student_profiles.school_id", "student_profiles.student_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "accessory_key IN ('glasses', 'crown', 'antenna', 'bowtie', 'star', "
            "'flower', 'heart', 'leaf', 'headband', 'moon')",
            name="accessory_key",
        ),
    )

    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    accessory_key: Mapped[str] = mapped_column(String(32), primary_key=True)


class StudentInterest(Base):
    __tablename__ = "student_interests"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "student_id"],
            ["student_profiles.school_id", "student_profiles.student_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "interest_key IN ('art_design', 'science', 'nature', 'space', "
            "'robotics', 'stories', 'sports', 'puzzles')",
            name="interest_key",
        ),
    )

    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    student_id: Mapped[UUID] = mapped_column(primary_key=True)
    interest_key: Mapped[str] = mapped_column(String(32), primary_key=True)


class AuthRateBucket(Base):
    __tablename__ = "auth_rate_buckets"
    __table_args__ = (
        CheckConstraint("octet_length(bucket_key) = 32", name="digest_length"),
        CheckConstraint("attempts > 0", name="positive_attempts"),
        Index("ix_auth_rate_buckets_window_started_at", "window_started_at"),
    )

    bucket_key: Mapped[bytes] = mapped_column(LargeBinary, primary_key=True)
    window_started_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(Integer)
