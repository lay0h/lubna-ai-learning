from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models import Base


class CVRunComparison(Base):
    __tablename__ = "cv_run_comparisons"
    __table_args__ = (
        ForeignKeyConstraint(
            ["school_id", "classroom_id", "membership_id"],
            [
                "classroom_memberships.school_id",
                "classroom_memberships.classroom_id",
                "classroom_memberships.id",
            ],
        ),
        ForeignKeyConstraint(
            ["school_id", "membership_id", "v1_run_id"],
            [
                "cv_training_runs.school_id",
                "cv_training_runs.membership_id",
                "cv_training_runs.id",
            ],
        ),
        ForeignKeyConstraint(
            ["school_id", "membership_id", "v2_run_id"],
            [
                "cv_training_runs.school_id",
                "cv_training_runs.membership_id",
                "cv_training_runs.id",
            ],
        ),
        UniqueConstraint(
            "school_id", "membership_id", "id", name="uq_cv_comparison_scope"
        ),
        UniqueConstraint("school_id", "membership_id", "v1_run_id", "v2_run_id"),
        Index(
            "ix_cv_comparisons_member_created",
            "school_id",
            "membership_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    v1_run_id: Mapped[UUID]
    v2_run_id: Mapped[UUID]
    change_type: Mapped[str] = mapped_column(String(32))
    rationale: Mapped[str] = mapped_column(String(500))
    comparison: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
