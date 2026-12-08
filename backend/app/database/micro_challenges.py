from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKeyConstraint, Index, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models import Base


class MicroAssignment(Base):
    __tablename__ = "micro_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "classroom_memberships.school_id",
                "classroom_memberships.classroom_id",
                "classroom_memberships.id",
            ],
        ),
        UniqueConstraint(
            "school_id", "membership_id", "id", name="uq_micro_assignment_scope"
        ),
        UniqueConstraint(
            "school_id",
            "membership_id",
            "fingerprint",
            name="uq_micro_assignment_fresh",
        ),
        Index(
            "ix_micro_assignment_profile",
            "school_id",
            "membership_id",
            "skill_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    skill_id: Mapped[str] = mapped_column(String(64))
    fingerprint: Mapped[str] = mapped_column(String(64))
    previous_id: Mapped[UUID | None]
    content: Mapped[dict] = mapped_column(JSONB)
    scoring: Mapped[dict] = mapped_column(JSONB)
    provenance: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MicroEvent(Base):
    __tablename__ = "micro_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "membership_id", "assignment_id"],
            [
                "micro_assignments.school_id",
                "micro_assignments.membership_id",
                "micro_assignments.id",
            ],
            ondelete="CASCADE",
        ),
        Index("ix_micro_event_assignment", "assignment_id", "created_at"),
        CheckConstraint("kind IN ('attempt', 'hint', 'reflection')", name="kind"),
    )

    school_id: Mapped[UUID] = mapped_column(primary_key=True)
    membership_id: Mapped[UUID] = mapped_column(primary_key=True)
    event_id: Mapped[UUID] = mapped_column(primary_key=True)
    assignment_id: Mapped[UUID]
    kind: Mapped[str] = mapped_column(String(16))
    request: Mapped[dict] = mapped_column(JSONB)
    outcome: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
