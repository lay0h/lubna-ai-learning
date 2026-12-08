from contextlib import asynccontextmanager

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
from app.config import Settings
from app.database.connection import create_database_engine, create_session_factory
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

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = config
        app.state.cv_training_manager = None
        engine = None
        if config.database_url is not None:
            config.access_key()
            engine = create_database_engine(config)
            app.state.t01_sessions = create_session_factory(engine)
            app.state.cv_training_manager = CVTrainingManager(
                app.state.t01_sessions, config
            )
        else:
            app.state.t01_sessions = None
        try:
            yield
        finally:
            manager = app.state.cv_training_manager
            if manager is not None:
                manager.shutdown()
                app.state.cv_training_manager = None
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
        response = await call_next(request)
        if request.url.path.startswith("/v1/schools/"):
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
    app.include_router(adaptive_router)
    app.include_router(micro_router)
    app.include_router(cv_router)
    app.include_router(cv_improvement_router)
    if config.flutter_web_dir is not None:
        app.mount(
            "/",
            StaticFiles(directory=config.flutter_web_dir, html=True),
            name="flutter",
        )
    return app


app = create_app()
