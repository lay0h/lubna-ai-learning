from datetime import datetime
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.models import Base


def bind_cv_membership(db, membership_id: UUID) -> None:
    db.execute(
        text("SELECT set_config('lubna.cv_membership', :member, true)"),
        {"member": str(membership_id)},
    )


class CVTrainingRun(Base):
    __tablename__ = "cv_training_runs"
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
            "school_id", "membership_id", "id", name="uq_cv_training_run_scope"
        ),
        CheckConstraint(
            "status IN ('queued', 'running', 'completed', 'cancelled', 'failed')",
            name="status",
        ),
        CheckConstraint("progress >= 0 AND progress <= 100", name="progress_range"),
        CheckConstraint(
            "selection_mode IN ('balanced', 'class_balance_experiment')",
            name="selection_mode",
        ),
        Index(
            "ix_cv_training_runs_member_created",
            "school_id",
            "membership_id",
            "created_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    school_id: Mapped[UUID]
    classroom_id: Mapped[UUID]
    membership_id: Mapped[UUID]
    dataset_id: Mapped[str] = mapped_column(String(64))
    dataset_version: Mapped[str] = mapped_column(String(32))
    manifest_sha256: Mapped[str] = mapped_column(String(64))
    category_id: Mapped[str] = mapped_column(String(32))
    selection_mode: Mapped[str] = mapped_column(
        String(32), default="balanced", server_default="balanced"
    )
    selected_asset_ids: Mapped[list] = mapped_column(JSONB)
    split_hashes: Mapped[dict] = mapped_column(JSONB)
    model_id: Mapped[str | None] = mapped_column(String(128))
    model_sha256: Mapped[str | None] = mapped_column(String(64))
    artifact_path: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16))
    stage: Mapped[str] = mapped_column(String(32))
    progress: Mapped[int] = mapped_column(Integer, default=0)
    result: Mapped[dict | None] = mapped_column(JSONB)
    error: Mapped[dict | None] = mapped_column(JSONB)
    cancel_requested_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
