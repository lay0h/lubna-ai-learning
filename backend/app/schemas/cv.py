from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

AssetId = Annotated[str, Field(pattern=r"^[0-9a-f]{24}$")]
ManifestSha = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]


class CreateCVRun(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dataset_id: Literal["lubna-interest-collections"]
    dataset_version: Literal["2.0.0-candidate"]
    manifest_sha256: ManifestSha
    category_id: Literal["animals", "fruits", "sports-balls"]
    selected_asset_ids: Annotated[list[AssetId], Field(min_length=2, max_length=40)]
    selection_mode: Literal["balanced", "class_balance_experiment"] = "balanced"
    operation_id: UUID | None = None


class CVRunView(BaseModel):
    run_id: UUID
    status: Literal["queued", "running", "completed", "cancelled", "failed"]
    stage: str
    progress: int = Field(ge=0, le=100)
    dataset_id: str
    dataset_version: str
    category_id: str
    selection_mode: Literal["balanced", "class_balance_experiment"] = "balanced"
    selected_count: int
    split_hashes: dict[str, str]
    model_id: str | None = None
    metrics: dict | None = None
    error: dict | None = None
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
