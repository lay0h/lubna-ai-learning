from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKeyConstraint,
    Integer,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models import Base


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "classroom_memberships.school_id",
                "classroom_memberships.classroom_id",
                "classroom_memberships.id",
            ],
        ),
        UniqueConstraint("school_id", "membership_id", "lesson"),
        UniqueConstraint("school_id", "id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    lesson: Mapped[str] = mapped_column(String(64))
    release: Mapped[str] = mapped_column(String(32))
    scene: Mapped[str] = mapped_column(String(32))
    revision: Mapped[int] = mapped_column(BigInteger)
    completed: Mapped[bool]
    visual_plan: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ActivityAttempt(Base):
    __tablename__ = "activity_attempts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "progress_id"],
            ["lesson_progress.school_id", "lesson_progress.id"],
            ondelete="CASCADE",
        ),
    )

    progress_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    activity: Mapped[str] = mapped_column(String(100))
    item: Mapped[str] = mapped_column(String(64))
    response: Mapped[dict] = mapped_column(JSONB)
    correct: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class ActivityHint(Base):
    __tablename__ = "activity_hints"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "progress_id"],
            ["lesson_progress.school_id", "lesson_progress.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("progress_id", "item", "hint_index"),
    )

    progress_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    item: Mapped[str] = mapped_column(String(64))
    hint_index: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
