from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateCVComparison(BaseModel):
    model_config = ConfigDict(extra="forbid")

    v1_run_id: UUID
    v2_run_id: UUID
    change_type: Literal["class_balance", "data_quality_improvement"]
    rationale: str = Field(min_length=8, max_length=500)
