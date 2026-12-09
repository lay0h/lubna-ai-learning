from base64 import b64encode
from contextlib import asynccontextmanager
from hmac import compare_digest
from pathlib import Path
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import OperationalError

from app.api.access import router as access_router
from app.api.adaptive import router as adaptive_router
from app.api.cv import router as cv_router
from app.api.cv_improvement import router as cv_improvement_router
from app.api.health import router as health_router
from app.api.learning import router as learning_router
from app.api.micro import router as micro_router
from app.api.teacher import router as teacher_router
from app.config import (
    HOSTED_TEAM_SCHOOL_SLUG,
    LOOPBACK_HOSTS,
    TEAM_TESTING_DATABASE_PREFIX,
    TEAM_TESTING_SCHOOL_SLUG,
    Settings,
)
from app.database.connection import (
    create_database_engine,
    create_session_factory,
    verify_hosted_demo_runtime,
    verify_hosted_team_runtime,
    verify_team_testing_runtime,
)
from app.database.models import PREVIEW_SCHOOL_SLUG
from app.schemas.access import Problem
from app.services.access_errors import AccessError
from app.services.cv_runs import CVTrainingManager

_PUBLIC_FIELDS = {
    "role",
    "username",
    "password",
    "classroom_code",
    "classroom_id",
    "avatar",
    "body",
    "light",
    "eye",
    "visor",
    "accessories",
    "fly",
    "interests",
    "preferred_activity",
}


def _verified_supabase_url(url) -> bool:
    query = dict(url.query)
    ssl_root = query.get("sslrootcert")
    trusted_roots_configured = ssl_root == "system" or (
        isinstance(ssl_root, str) and Path(ssl_root).is_file()
    )
    return (
        url.host is not None
        and (
            url.host.endswith(".pooler.supabase.com")
            or url.host.endswith(".supabase.co")
        )
        and query.get("sslmode") == "verify-full"
        and trusted_roots_configured
    )


def _problem(
    status: int, code: str, title: str, errors=(), headers=None
) -> JSONResponse:
    body = Problem(
        type=f"urn:lubna:problem:{code.lower()}",
        title=title,
        status=status,
        code=code,
        errors=list(errors),
    )
    return JSONResponse(
        body.model_dump(),
        status_code=status,
        media_type="application/problem+json",
        headers=headers,
    )


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()
    hosted_demo = config.hosted_demo_school_slug
    hosted_team = config.hosted_team_testing
    hosted_reviewed = config.t04_hosted_mode == "reviewed"
    reviewed_storage = (
        config.t04_reviewed_rag_storage_email, config.t04_reviewed_rag_storage_password,
    )
    hosted_review_approval = (
        config.t04_reviewed_rag_hosted_corpus_sha256, config.t04_reviewed_rag_hosted_questions,
        *reviewed_storage,
    )
    reviewed_rag = any((
        config.t04_reviewed_rag_dir, config.t04_reviewed_rag_student_id,
        config.t04_reviewed_rag_embedding_port, config.t04_reviewed_rag_openai_key,
        config.t04_reviewed_rag_external_authorized, config.t04_reviewed_rag_provider != "local",
        hosted_reviewed, *hosted_review_approval,
    ))
    if reviewed_rag:
        if hosted_reviewed:
            from app.services.reviewed_rag_index import CORPUS_HASH

            if not hosted_team or hosted_demo != HOSTED_TEAM_SCHOOL_SLUG or config.team_testing:
                raise RuntimeError("Hosted reviewed RAG requires the dedicated synthetic-render team deployment.")
            if config.t04_reviewed_rag_provider != "openai" or config.t04_reviewed_rag_embedding_port:
                raise RuntimeError("Hosted reviewed RAG requires the pinned OpenAI profile and no local encoder.")
            if config.t04_reviewed_rag_hosted_corpus_sha256 != CORPUS_HASH:
                raise RuntimeError("Hosted reviewed RAG requires approval for the exact reviewed corpus hash.")
            if not config.t04_reviewed_rag_hosted_questions:
                raise RuntimeError("Hosted reviewed RAG requires approved synthetic questions.")
            if any(reviewed_storage):
                if not all(reviewed_storage) or config.t04_reviewed_rag_dir is not None:
                    raise RuntimeError("Use either the private T04 Storage reader or a local mount for the bundle.")
                if config.t04_reviewed_rag_storage_email.strip().casefold() == (
                    config.cv_storage_email or ""
                ).strip().casefold():
                    raise RuntimeError("Use a dedicated T04 Storage reader separate from the CV account.")
        elif any(hosted_review_approval):
            raise RuntimeError("Hosted reviewed RAG approvals apply only to the reviewed hosted profile.")
        elif not config.team_testing or hosted_demo or hosted_team or config.full_journey_preview:
            raise RuntimeError("Reviewed RAG requires the dedicated loopback team-testing mode.")
        bundle_dir = config.t04_reviewed_rag_dir
        if config.t04_reviewed_rag_student_id is None or (bundle_dir is None and not all(reviewed_storage)):
            raise RuntimeError("Set a private reviewed RAG bundle and the authorized adult student ID.")
        if config.flutter_web_dir and bundle_dir and bundle_dir.resolve().is_relative_to(
            config.flutter_web_dir.resolve()
        ):
            raise RuntimeError("The reviewed RAG bundle must be outside the static web directory.")
        if config.t04_reviewed_rag_provider == "openai":
            if not config.t04_reviewed_rag_external_authorized or not config.t04_reviewed_rag_openai_key:
                raise RuntimeError("The reviewed OpenAI RAG requires explicit external authorization and credentials.")
        elif not (config.t04_local_model_port and config.t04_reviewed_rag_embedding_port):
            raise RuntimeError("Set the loopback generation and embedding ports for reviewed RAG.")
        elif config.t04_reviewed_rag_openai_key or config.t04_reviewed_rag_external_authorized:
            raise RuntimeError("Remove external provider settings when using local reviewed RAG.")
        if not hosted_reviewed:
            config = config.model_copy(update={"t04_tutor_preview": True})
    team_authorization = b""
    if hosted_team and hosted_demo != HOSTED_TEAM_SCHOOL_SLUG:
        raise RuntimeError("Hosted team testing requires the dedicated synthetic-render school.")
    hosted_host = urlsplit(config.hosted_demo_origin).netloc if config.hosted_demo_origin else None
    if bool(hosted_demo) != bool(hosted_host):
        raise RuntimeError("Set both hosted demo school and origin.")
    if hosted_demo:
        if any((
            config.full_journey_preview, config.team_testing, config.discovery_preview,
            config.discovery_student_flow, config.vision_student_flow, config.language_student_flow,
            config.detective_v2_student_flow, config.prompt_lab_v2_student_flow,
            config.cv_internal_preview_enabled, config.cv_student_enabled, config.vision_mission_preview,
            config.t04_tutor_preview, config.t04_local_model_port, config.t14_adult_research_student_id,
            config.allow_loopback_http_cookie, config.local_demo_passwords,
            config.migration_database_url, config.t15_provider != "bank",
        )):
            raise RuntimeError("Hosted demos require classroom mode and the local question bank.")
        if not _verified_supabase_url(config.runtime_url()):
            raise RuntimeError("Hosted demos require a verify-full Supabase runtime connection.")
    if hosted_team:
        if not all((
            config.cv_dataset_root, config.cv_model_dir, config.cv_storage_project_url,
            config.cv_storage_publishable_key, config.cv_storage_email, config.cv_storage_password,
            config.hosted_team_access_password,
        )):
            raise RuntimeError("Hosted team testing requires the private storage and team access settings.")
        if config.t04_hosted_mode == "provider" and not all((
            config.t04_hosted_url, config.t04_hosted_model, config.t04_hosted_api_key,
        )):
            raise RuntimeError("Hosted tutor provider mode requires the tutor endpoint, model and API key.")
        if config.cv_storage_bucket != "labna-team-cv":
            raise RuntimeError("Hosted team testing requires the private labna-team-cv bucket.")
        database = config.runtime_url()
        database_host = database.host or ""
        if database_host.startswith("db.") and database_host.endswith(".supabase.co"):
            project = database_host.removeprefix("db.").removesuffix(".supabase.co")
        else:
            _, _, project = (database.username or "").rpartition(".")
        if not project or config.cv_storage_project_url.rstrip("/") != f"https://{project}.supabase.co":
            raise RuntimeError("Hosted CV storage must use the same Supabase project as LABNA PostgreSQL.")
        if config.flutter_web_dir and any(
            path.resolve().is_relative_to(config.flutter_web_dir.resolve())
            for path in (config.cv_dataset_root, config.cv_model_dir)
        ):
            raise RuntimeError("Private CV data and artifacts must be outside the static web directory.")
        password = config.hosted_team_access_password.get_secret_value()
        if len(password) < 32 or not password.isascii() or any(c.isspace() or not c.isprintable() for c in password):
            raise RuntimeError("Use a random printable team access password of at least 32 characters.")
        team_authorization = b64encode(b"labna-team:" + password.encode("ascii"))
        config = config.model_copy(update={
            "discovery_student_flow": True,
            "vision_student_flow": True,
            "language_student_flow": True,
            "detective_v2_student_flow": True,
            "prompt_lab_v2_student_flow": True,
            "cv_student_enabled": True,
            "cv_internal_preview_enabled": True,
            "vision_mission_preview": True,
            "t04_tutor_preview": config.t04_hosted_mode != "disabled",
        })
    if config.team_testing:
        config.validate_team_testing_database()
        if config.full_journey_preview or config.discovery_preview or config.local_demo_passwords:
            raise RuntimeError("Team testing uses standard classroom permissions and credentials.")
        if config.t15_provider != "bank":
            raise RuntimeError("Team testing uses the local T15 question bank.")
        config.discovery_student_flow = True
        config.vision_student_flow = True
        config.language_student_flow = True
        config.detective_v2_student_flow = True
        config.prompt_lab_v2_student_flow = True
        config.allow_loopback_http_cookie = True
    elif config.database_url is not None and (
        config.runtime_url().database or ""
    ).startswith(TEAM_TESTING_DATABASE_PREFIX):
        raise RuntimeError("The dedicated team database requires team testing mode.")
    synthetic_journey = config.full_journey_preview or config.team_testing
    if (
        config.cv_student_enabled or config.cv_internal_preview_enabled
        or config.vision_mission_preview
    ) and not ((synthetic_journey or hosted_team) and config.vision_student_flow):
        raise RuntimeError("Draft vision stations require the synthetic Full Journey Preview or team testing.")
    if config.cv_student_enabled != config.cv_internal_preview_enabled:
        raise RuntimeError("T05 candidate training requires both internal CV flags.")
    if config.t04_tutor_preview and not (synthetic_journey or hosted_team):
        raise RuntimeError("T04 tutor requires the synthetic Full Journey Preview or team testing.")
    local_preview_database = False
    if config.full_journey_preview:
        if config.database_url is None:
            raise RuntimeError("Full Journey Preview requires a PostgreSQL connection.")
        database_url = config.runtime_url()
        local_preview_database = (
            database_url.host in LOOPBACK_HOSTS
            and (database_url.database or "").startswith("lubna_preview_")
        )
        if database_url.host in LOOPBACK_HOSTS and not local_preview_database:
            raise RuntimeError("Local Full Journey Preview requires a lubna_preview_* database.")
        if not local_preview_database:
            if not _verified_supabase_url(database_url):
                raise RuntimeError(
                    "Supabase preview requires sslmode=verify-full and the configured CA file."
                )
            if config.migration_database_url is None:
                raise RuntimeError("Supabase preview requires a separate migration connection.")
            migration_url = config.migration_url()
            if (
                not _verified_supabase_url(migration_url)
                or migration_url.host != database_url.host
                or migration_url.port != database_url.port
                or migration_url.database != database_url.database
                or migration_url.username == database_url.username
            ):
                raise RuntimeError(
                    "Runtime and migration connections must target the same Supabase database "
                    "with verify-full TLS and separate roles."
                )
        config.discovery_student_flow = True
        config.discovery_preview = local_preview_database
        config.vision_student_flow = True
        config.language_student_flow = True
        config.detective_v2_student_flow = True
        config.prompt_lab_v2_student_flow = True
        config.allow_loopback_http_cookie = True
        config.local_demo_passwords = local_preview_database and config.local_demo_passwords
    if config.t14_adult_research_student_id is not None and not (
        local_preview_database or config.team_testing
    ):
        raise RuntimeError("T14 adult research requires the local synthetic journey.")
    if config.t14_hosted_camera:
        from app.api.engagement import validate_hosted_runtime

        validate_hosted_runtime(config)
    elif config.t14_hosted_adult_research_student_id or config.t14_hosted_runtime_dir:
        raise RuntimeError("Set hosted T14 settings only for the enabled adult research profile.")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = config
        app.state.cv_training_manager = None
        app.state.cv_dataset_registry = None
        app.state.reviewed_tutor = None
        engine = None
        try:
            if config.database_url is not None:
                config.access_key()
                engine = create_database_engine(config)
                if config.team_testing:
                    verify_team_testing_runtime(engine)
                if hosted_demo:
                    try:
                        verify_hosted_demo_runtime(engine, hosted_demo)
                        if hosted_team:
                            verify_hosted_team_runtime(engine)
                    except OperationalError:
                        raise RuntimeError("The hosted demo database connection is unavailable.") from None
                app.state.t01_sessions = create_session_factory(engine)
                if hosted_team:
                    from app.services.cv_cloud_storage import CloudCVStorage

                    storage = CloudCVStorage(
                        project_url=config.cv_storage_project_url,
                        publishable_key=config.cv_storage_publishable_key.get_secret_value(),
                        email=config.cv_storage_email,
                        password=config.cv_storage_password.get_secret_value(),
                        bucket=config.cv_storage_bucket,
                    )
                    app.state.cv_dataset_registry = storage.dataset_registry(config.cv_dataset_root)
                    app.state.cv_training_manager = CVTrainingManager(
                        app.state.t01_sessions, config, cloud_storage=storage,
                        dataset_registry=app.state.cv_dataset_registry,
                    )
                elif config.cv_internal_preview_enabled:
                    app.state.cv_training_manager = CVTrainingManager(app.state.t01_sessions, config)
            if reviewed_rag:
                from app.services.reviewed_rag import create_reviewed_tutor

                app.state.reviewed_tutor = create_reviewed_tutor(config)
            yield
        finally:
            app.state.reviewed_tutor = None
            if app.state.cv_training_manager is not None:
                app.state.cv_training_manager.shutdown()
            if engine is not None:
                app.state.t01_sessions = None
                engine.dispose()

    app = FastAPI(
        title="LUBNA",
        version="0.1.0",
        lifespan=lifespan,
        telemetry={
            "tracing": False,
            "metrics": False,
            "logs": False,
            "auto_configure": False,
        },
    )

    @app.middleware("http")
    async def prevent_access_response_caching(request: Request, call_next):
        if hosted_host and request.scope["path"] != "/healthz":
            if request.headers.get("host") != hosted_host:
                return _problem(404, "DEMO_UNAVAILABLE", "This demo is unavailable.")
            # Render terminates TLS. Use the configured public origin and the
            # socket client address instead of caller-supplied forwarding headers.
            request.scope["scheme"] = "https"
            if hosted_team:
                scheme, _, credential = request.headers.get("authorization", "").partition(" ")
                if scheme.lower() != "basic" or not compare_digest(
                    credential.encode("latin-1"), team_authorization
                ):
                    return _problem(
                        401, "TEAM_AUTH_REQUIRED", "Authorized LABNA team access is required.",
                        headers={
                            "WWW-Authenticate": 'Basic realm="LABNA Team"',
                            "Cache-Control": "no-store",
                        },
                    )
        if synthetic_journey:
            if (
                request.client is None or request.client.host not in {"127.0.0.1", "::1"}
                or (config.team_testing and request.url.hostname not in LOOPBACK_HOSTS)
            ):
                return _problem(404, "PREVIEW_UNAVAILABLE", "Local journey preview is disabled.")
            path_parts = request.url.path.strip("/").split("/")
            slug = TEAM_TESTING_SCHOOL_SLUG if config.team_testing else PREVIEW_SCHOOL_SLUG
            if (len(path_parts) >= 3 and path_parts[:2] == ["v1", "schools"]
                    and path_parts[2] != slug):
                return _problem(404, "PREVIEW_UNAVAILABLE", "Local journey preview is disabled.")
        response = await call_next(request)
        if hosted_demo:
            # The Flutter document owns capture. The sandboxed lesson frame never receives it.
            camera = (
                "self" if config.t14_hosted_camera
                and request.scope["path"] in {"/", "/index.html"} else ""
            )
            response.headers["Permissions-Policy"] = f"camera=({camera}), microphone=()"
        if hosted_team or request.url.path.startswith("/v1/schools/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(AccessError)
    async def handle_access_error(_request: Request, exc: AccessError):
        return _problem(exc.status, exc.code, exc.title, exc.errors, exc.headers)

    @app.exception_handler(RequestValidationError)
    async def handle_validation(_request: Request, exc: RequestValidationError):
        errors = {}
        required = {
            "username": "REQUIRED_USERNAME",
            "password": "REQUIRED_PASSWORD",
            "classroom_code": "REQUIRED_CLASSROOM_CODE",
        }
        for violation in exc.errors():
            location = violation["loc"]
            fields = [
                part
                for part in location[1:]
                if isinstance(part, str) and part in _PUBLIC_FIELDS
            ]
            if fields:
                field = ".".join(fields)
                code = (
                    required.get(field)
                    if violation["type"] in {"missing", "string_too_short", "too_short"}
                    else None
                )
                if (
                    code is None
                    and field == "password"
                    and violation["type"] in {"string_too_long", "too_long"}
                ):
                    code = "WEAK_PASSWORD"
                errors[field] = {"field": field, "code": code or "INVALID_FIELD"}
        return _problem(
            422, "VALIDATION_ERROR", "Check the submitted values.", errors.values()
        )

    @app.exception_handler(OperationalError)
    async def handle_database_unavailable(_request: Request, _exc: OperationalError):
        return _problem(
            503, "CONNECTION_ERROR", "The access service is unavailable. Try again."
        )

    app.include_router(health_router)
    app.include_router(access_router)
    app.include_router(learning_router)
    if config.t14_hosted_camera:
        from app.api.engagement import router as engagement_router

        app.include_router(engagement_router)
    app.include_router(adaptive_router)
    app.include_router(micro_router)
    app.include_router(teacher_router)
    app.include_router(cv_router)
    app.include_router(cv_improvement_router)
    allow_remote_journey = config.full_journey_preview or hosted_team
    if config.language_student_flow:
        from app.api import (
            language_context,  # noqa: F401
            language_final,
            language_prediction,  # noqa: F401
        )
        from app.api.language_lab import router as language_router

        if config.runtime_url().host not in LOOPBACK_HOSTS and not allow_remote_journey:
            raise RuntimeError("The local Language Lab rollout requires a loopback database.")
        app.include_router(language_router)
        app.include_router(language_final.router)
    if config.vision_student_flow and config.runtime_url().host not in LOOPBACK_HOSTS and not allow_remote_journey:
        raise RuntimeError("The local Visual Intelligence rollout requires a loopback database.")
    if config.detective_v2_student_flow:
        if config.database_url is None or (config.runtime_url().host not in LOOPBACK_HOSTS and not allow_remote_journey):
            raise RuntimeError("The local Detective V2 rollout requires a loopback database.")
        from app.api.detective_v2 import ROUTE as detective_v2_router

        app.include_router(detective_v2_router)
    if config.prompt_lab_v2_student_flow:
        if config.database_url is None or (config.runtime_url().host not in LOOPBACK_HOSTS and not allow_remote_journey):
            raise RuntimeError("The local Prompt Lab V2 rollout requires a loopback database.")
        from app.api.prompt_lab_v2 import ROUTE as prompt_lab_v2_router

        app.include_router(prompt_lab_v2_router)
    if config.discovery_student_flow:
        from sqlalchemy.engine import make_url

        from app.api.discovery_student import router as discovery_student_router

        if config.database_url is None or (
            make_url(config.database_url.get_secret_value()).host not in LOOPBACK_HOSTS
            and not allow_remote_journey
        ):
            raise RuntimeError("The local Discovery rollout requires a loopback database.")
        app.include_router(discovery_student_router)
    if config.discovery_preview:
        from sqlalchemy.engine import make_url

        from app.api.discovery_preview import PreviewStore
        from app.api.discovery_preview import router as discovery_router

        if config.database_url is None or (
            make_url(config.database_url.get_secret_value()).host not in LOOPBACK_HOSTS
            and not config.full_journey_preview
        ):
            raise RuntimeError("Discovery preview requires a loopback database.")
        app.state.discovery_preview = PreviewStore(config.discovery_preview_state)
        app.include_router(discovery_router)
    if config.full_journey_preview:
        from app.api.full_journey_preview import router as preview_router

        app.include_router(preview_router)
    if config.t04_tutor_preview:
        from app.api.tutor import router as tutor_router

        app.include_router(tutor_router)
    if config.flutter_web_dir is not None:
        app.mount(
            "/",
            StaticFiles(directory=config.flutter_web_dir, html=True),
            name="flutter",
        )
    return app


app = create_app()
