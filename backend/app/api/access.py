from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.config import HOSTED_TEAM_SCHOOL_SLUG, TEAM_TESTING_SCHOOL_SLUG
from app.database.models import PREVIEW_SCHOOL_SLUG
from app.schemas.access import (
    Avatar,
    ClassroomList,
    IssuedSession,
    Onboarding,
    Problem,
    ProfileView,
    RegisterStudent,
    SessionView,
    SignIn,
    SwitchClassroom,
)
from app.services import access, profiles
from app.services.access_errors import AccessError

router = APIRouter(
    prefix="/v1/schools/{school_slug}",
    tags=["T01 authentication and classroom access"],
    responses={
        code: {"model": Problem, "description": description}
        for code, description in [
            (401, "Invalid credentials or session"),
            (403, "Access denied"),
            (404, "Resource unavailable"),
            (409, "Conflict"),
            (412, "Profile version mismatch"),
            (422, "Invalid request"),
            (428, "Profile version required"),
            (429, "Too many attempts"),
            (503, "Service unavailable"),
        ]
    },
)
bearer = HTTPBearer(auto_error=False, bearerFormat="Opaque session token")
SchoolSlug = Annotated[str, Path(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=63)]
Credentials = Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)]
IfMatch = Annotated[str | None, Header(alias="If-Match")]


def database_session(request: Request, school_slug: SchoolSlug):
    settings = request.app.state.settings
    if settings.hosted_demo_school_slug and school_slug != settings.hosted_demo_school_slug:
        raise AccessError(404, "DEMO_UNAVAILABLE", "This demo is unavailable.")
    preview_mode = settings.full_journey_preview
    if (
        preview_mode != (school_slug == PREVIEW_SCHOOL_SLUG)
        or settings.team_testing != (school_slug == TEAM_TESTING_SCHOOL_SLUG)
    ):
        raise AccessError(404, "PREVIEW_UNAVAILABLE", "This preview is unavailable.")
    factory = getattr(request.app.state, "t01_sessions", None)
    if factory is None:
        raise AccessError(
            503, "CONNECTION_ERROR", "The access service is unavailable. Try again."
        )
    with factory() as db:
        db.info.update(
            school_slug=school_slug, full_journey_preview=preview_mode,
            preview_mode=preview_mode, team_testing=settings.team_testing,
            hosted_team_testing=settings.hosted_team_testing and school_slug == HOSTED_TEAM_SCHOOL_SLUG,
            settings=settings,
        )
        yield db


Database = Annotated[Session, Depends(database_session)]


def _token(credentials: HTTPAuthorizationCredentials | None) -> str | None:
    return credentials.credentials if credentials else None


def _cookie_path(slug: str) -> str:
    return f"/v1/schools/{slug}/"


def _origin(request: Request) -> str:
    return f"{request.url.scheme}://{request.url.netloc}"


def _web(request: Request) -> bool:
    return request.headers.get("X-Lubna-Session") == "cookie" or request.headers.get(
        "origin"
    ) == _origin(request)


def _secure_cookie(request: Request) -> bool:
    if request.url.scheme == "https":
        return True
    if (
        request.app.state.settings.allow_loopback_http_cookie
        and request.url.hostname
        in {
            "localhost",
            "127.0.0.1",
            "::1",
        }
    ):
        return False
    raise AccessError(403, "ACCESS_DENIED", "HTTPS is required for browser sign-in.")


def _check_web_origin(request: Request) -> None:
    if request.headers.get("origin") != _origin(request):
        raise AccessError(403, "ACCESS_DENIED", "The browser origin is not allowed.")


def browser_or_bearer(
    request: Request,
    school_slug: SchoolSlug,
    credentials: Credentials,
) -> str | None:
    cookie = request.cookies.get("lubna_t01")
    if cookie is not None or _web(request):
        _secure_cookie(request)
        if credentials is not None:
            raise AccessError(403, "ACCESS_DENIED", "Use one session transport.")
        if request.method not in {"GET", "HEAD"}:
            _check_web_origin(request)
        return cookie
    return _token(credentials)


SessionToken = Annotated[str | None, Depends(browser_or_bearer)]


def _issued(request: Request, response: Response, slug: str, issued: IssuedSession):
    if not _web(request):
        return issued
    response.set_cookie(
        "lubna_t01",
        issued.session_token,
        path=_cookie_path(slug),
        httponly=True,
        secure=_secure_cookie(request),
        samesite="strict",
        expires=issued.expires_at,
    )
    return SessionView.model_validate(issued.model_dump())


def _check_issuance(request: Request) -> None:
    if _web(request):
        _secure_cookie(request)
        _check_web_origin(request)
    elif request.headers.get("origin") or request.cookies.get("lubna_t01"):
        raise AccessError(
            403, "ACCESS_DENIED", "Browser sign-in requires cookie transport."
        )


def _limit(db: Session, request: Request, slug: str, username: str) -> None:
    now = datetime.now(UTC)
    with db.begin():
        allowed = access.count_auth_attempts(
            db,
            request.app.state.settings,
            slug,
            username,
            request.client.host if request.client else "unknown",
            now,
        )
    if not allowed:
        raise AccessError(
            429,
            "RATE_LIMITED",
            "Too many attempts. Try again shortly.",
            headers={"Retry-After": str(60 - now.second)},
        )


@router.post(
    "/auth/student/register",
    response_model=IssuedSession | SessionView,
    status_code=201,
)
def register_student(
    school_slug: SchoolSlug,
    data: RegisterStudent,
    request: Request,
    db: Database,
    response: Response,
):
    _check_issuance(request)
    _limit(db, request, school_slug, data.username)
    with db.begin():
        now = datetime.now(UTC)
        issued = access.register_student(
            db,
            school_slug,
            data,
            request.app.state.settings,
            now,
            local_demo=(
                _web(request)
                and request.url.hostname in {"127.0.0.1", "::1", "localhost"}
                and request.client is not None
                and request.client.host in {"127.0.0.1", "::1"}
            ),
        )
        if _web(request):
            access.revoke(db, school_slug, request.cookies.get("lubna_t01"), now)
    return _issued(request, response, school_slug, issued)


@router.post("/auth/session", response_model=IssuedSession | SessionView)
def sign_in(
    school_slug: SchoolSlug,
    data: SignIn,
    request: Request,
    db: Database,
    response: Response,
):
    _check_issuance(request)
    _limit(db, request, school_slug, data.username)
    with db.begin():
        now = datetime.now(UTC)
        issued = access.sign_in(db, school_slug, data, request.app.state.settings, now)
        if _web(request):
            access.revoke(db, school_slug, request.cookies.get("lubna_t01"), now)
    return _issued(request, response, school_slug, issued)


@router.get("/auth/session", response_model=SessionView)
def current_session(school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        return access.authenticate(db, school_slug, token, datetime.now(UTC)).view()


@router.delete("/auth/session", status_code=204)
def sign_out(
    school_slug: SchoolSlug, token: SessionToken, db: Database, response: Response
):
    with db.begin():
        access.revoke(db, school_slug, token, datetime.now(UTC))
    response.delete_cookie("lubna_t01", path=_cookie_path(school_slug))


@router.get("/me/classrooms", response_model=ClassroomList)
def teacher_classrooms(school_slug: SchoolSlug, token: SessionToken, db: Database):
    with db.begin():
        principal = access.authenticate(
            db, school_slug, token, datetime.now(UTC), role="teacher"
        )
        return ClassroomList(items=access.teacher_classrooms(db, principal))


@router.post("/auth/session/classroom", response_model=IssuedSession | SessionView)
def switch_classroom(
    school_slug: SchoolSlug,
    data: SwitchClassroom,
    token: SessionToken,
    db: Database,
    request: Request,
    response: Response,
):
    _check_issuance(request)
    now = datetime.now(UTC)
    with db.begin():
        principal = access.authenticate(
            db, school_slug, token, now, role="teacher", replace=True
        )
        issued = access.switch_classroom(db, principal, data.classroom_id, now)
    return _issued(request, response, school_slug, issued)


@router.get("/me/student-profile", response_model=ProfileView)
def student_profile(
    school_slug: SchoolSlug, token: SessionToken, db: Database, response: Response
):
    with db.begin():
        principal = access.authenticate(
            db, school_slug, token, datetime.now(UTC), role="student"
        )
        profile = profiles.get_profile(db, principal)
    response.headers["ETag"] = profiles.profile_etag(profile.version)
    return profile


@router.put("/me/student-profile/onboarding", response_model=ProfileView)
def save_onboarding(
    school_slug: SchoolSlug,
    data: Onboarding,
    token: SessionToken,
    db: Database,
    response: Response,
    if_match: IfMatch = None,
):
    now = datetime.now(UTC)
    with db.begin():
        principal = access.authenticate(db, school_slug, token, now, role="student")
        profile = profiles.complete_onboarding(db, principal, data, if_match, now)
    response.headers["ETag"] = profiles.profile_etag(profile.version)
    return profile


@router.put("/me/student-profile/avatar", response_model=ProfileView)
def save_avatar(
    school_slug: SchoolSlug,
    data: Avatar,
    token: SessionToken,
    db: Database,
    response: Response,
    if_match: IfMatch = None,
):
    with db.begin():
        principal = access.authenticate(
            db, school_slug, token, datetime.now(UTC), role="student"
        )
        profile = profiles.update_avatar(db, principal, data, if_match)
    response.headers["ETag"] = profiles.profile_etag(profile.version)
    return profile
