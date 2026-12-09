"""Deliver the pinned local camera runtime only to the hosted adult research account."""

from fastapi import APIRouter, Request
from fastapi.responses import FileResponse

from app.api.access import Database, SchoolSlug, SessionToken
from app.api.learning import principal
from app.config import HOSTED_TEAM_SCHOOL_SLUG, Settings
from app.services.access_errors import AccessError

router = APIRouter(
    prefix="/v1/schools/{school_slug}/learning/t14-research",
    include_in_schema=False,
)

RUNTIME_TYPES = {
    "camera-host.mjs": "text/javascript",
    "engagement-policy.mjs": "text/javascript",
    "support-suggestion.mjs": "text/javascript",
    "vision_bundle.mjs": "text/javascript",
    "face_landmarker.task": "application/octet-stream",
    "wasm/vision_wasm_internal.js": "text/javascript",
    "wasm/vision_wasm_internal.wasm": "application/wasm",
    "wasm/vision_wasm_nosimd_internal.js": "text/javascript",
    "wasm/vision_wasm_nosimd_internal.wasm": "application/wasm",
}


def validate_hosted_runtime(settings: Settings) -> None:
    runtime = settings.t14_hosted_runtime_dir
    web = settings.flutter_web_dir
    if (
        not settings.hosted_team_testing
        or settings.hosted_demo_school_slug != HOSTED_TEAM_SCHOOL_SLUG
        or not settings.hosted_demo_origin
        or settings.t14_hosted_adult_research_student_id is None
        or runtime is None or not runtime.is_absolute()
        or web is None or runtime.resolve().is_relative_to(web.resolve())
    ):
        raise RuntimeError("Hosted T14 requires an adult research account and a private camera runtime.")
    if any(not (runtime / resource).is_file() for resource in RUNTIME_TYPES):
        raise RuntimeError("Stage the complete reviewed MediaPipe runtime before enabling hosted T14.")


@router.get("/{resource:path}")
def research_asset(
    resource: str, request: Request, school_slug: SchoolSlug, token: SessionToken, db: Database,
):
    settings = request.app.state.settings
    media_type = RUNTIME_TYPES.get(resource)
    if not media_type:
        raise AccessError(404, "RESEARCH_UNAVAILABLE", "The camera research resource is unavailable.")
    with db.begin():
        student = principal(db, school_slug, token)
        if not settings.allows_hosted_camera_for(
            school_slug, student.account.id, student.account.username_key,
        ):
            raise AccessError(404, "RESEARCH_UNAVAILABLE", "The camera research resource is unavailable.")
    return FileResponse(
        settings.t14_hosted_runtime_dir / resource,
        media_type=media_type,
        headers={"Cross-Origin-Resource-Policy": "same-origin", "X-Content-Type-Options": "nosniff"},
    )
