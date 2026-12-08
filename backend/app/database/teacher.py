from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Identity,
    Index,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models import Base


class TeacherEvent(Base):
    __tablename__ = "teacher_events"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id"], ["classrooms.school_id", "classrooms.id"]
        ),
        ForeignKeyConstraint(
            ["school_id", "classroom_id", "actor_membership_id"],
            [
                "classroom_memberships.school_id",
                "classroom_memberships.classroom_id",
                "classroom_memberships.id",
            ],
        ),
        UniqueConstraint("school_id", "classroom_id", "event_id"),
        Index(
            "ix_teacher_events_classroom_order", "school_id", "classroom_id", "sequence"
        ),
        Index(
            "uq_teacher_world_request", "school_id", "classroom_id",
            text("(payload->>'student_id')"), text("(payload->>'to_world')"),
            unique=True, postgresql_where=text(
                "kind = 'approval-requested' AND payload->>'scope' = 'world'"
            ),
        ),
        Index(
            "uq_teacher_world_decision", "school_id", "classroom_id",
            text("(payload->>'approval_id')"),
            unique=True, postgresql_where=text(
                "kind IN ('approval-approved', 'approval-rejected') AND payload->>'scope' = 'world'"
            ),
        ),
        CheckConstraint(
            "kind IN ('bounds-set', 'lesson-assigned', 'approval-requested', "
            "'approval-approved', 'approval-rejected')",
            name="event_kind",
        ),
        CheckConstraint(
            "(actor_membership_id IS NULL) = (kind = 'approval-requested')",
            name="event_actor",
        ),
        CheckConstraint(
            "(payload->>'scope') IS DISTINCT FROM 'world' OR ("
            "kind IN ('approval-requested', 'approval-approved', 'approval-rejected') "
            "AND COALESCE(payload->>'student_id', '') <> '' "
            "AND COALESCE(payload->>'from_world', '') <> '' "
            "AND COALESCE(payload->>'to_world', '') <> '' "
            "AND payload->>'from_world' <> payload->>'to_world' "
            "AND (kind = 'approval-requested' OR COALESCE(payload->>'approval_id', '') <> ''))",
            name="world_payload",
        ),
    )

    sequence: Mapped[int] = mapped_column(BigInteger, Identity(), primary_key=True)
    event_id: Mapped[UUID]
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    actor_membership_id: Mapped[UUID | None]
    kind: Mapped[str] = mapped_column(String(24))
    payload: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
