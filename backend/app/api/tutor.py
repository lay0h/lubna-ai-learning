from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, StringConstraints

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.services.tutor import respond

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/tutor/v1", tags=["T04 preview"]
)


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)
    ]
    world: (
        Literal[
            "discover_ai",
            "visual_intelligence",
            "language_lab",
            "ai_detective",
            "prompt_lab",
        ]
        | None
    ) = None


@router.post("/question")
def ask(
    school_slug: SchoolSlug,
    token: SessionToken,
    db: Database,
    data: Question,
    request: Request,
):
    with db.begin():
        principal(db, school_slug, token)
    settings = request.app.state.settings
    return respond(
        data.question,
        data.world,
        settings.t04_local_model_port,
        hosted=(
            settings
            if settings.hosted_team_testing and settings.t04_hosted_mode == "provider"
            else None
        ),
    )
