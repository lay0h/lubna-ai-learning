import re
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError

from app.services.adaptive_learning import DifficultyBounds

ROOT_ENV = Path(__file__).resolve().parents[2] / ".env"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})
TEAM_TESTING_DATABASE_PREFIX = "lubna_preview_team_"
TEAM_TESTING_SCHOOL_SLUG = "synthetic-team-testing"
HOSTED_TEAM_SCHOOL_SLUG = "synthetic-render"
TEAM_TESTING_RESEARCH_USERNAME = "adult-research"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="LUBNA_",
        env_file=ROOT_ENV,
        env_file_encoding="utf-8",
        env_ignore_empty=True,
        extra="ignore",
        hide_input_in_errors=True,
    )

    database_url: SecretStr | None = None
    migration_database_url: SecretStr | None = None
    t01_secret_key: SecretStr | None = Field(default=None, repr=False)
    session_ttl_seconds: int = Field(default=1800, ge=1, le=86400)
    auth_ip_limit: int = Field(default=60, ge=1)
    auth_identity_limit: int = Field(default=10, ge=1)
    flutter_web_dir: Path | None = None
    allow_loopback_http_cookie: bool = False
    local_demo_passwords: bool = False
    hosted_demo_school_slug: str | None = None
    hosted_demo_origin: str | None = None
    hosted_team_testing: bool = False
    hosted_team_access_password: SecretStr | None = Field(default=None, repr=False)
    discovery_preview: bool = False
    discovery_student_flow: bool = False
    vision_student_flow: bool = False
    vision_mission_preview: bool = False
    cv_student_enabled: bool = False
    cv_internal_preview_enabled: bool = False
    cv_dataset_root: Path | None = None
    cv_model_dir: Path | None = None
    cv_storage_project_url: str | None = None
    cv_storage_publishable_key: SecretStr | None = Field(default=None, repr=False)
    cv_storage_email: str | None = Field(default=None, repr=False)
    cv_storage_password: SecretStr | None = Field(default=None, repr=False)
    cv_storage_bucket: str = "labna-team-cv"
    cv_runtime_budget_seconds: int = Field(default=120, ge=30, le=600)
    cv_max_active_runs: int = Field(default=2, ge=1, le=8)
    language_student_flow: bool = False
    detective_v2_student_flow: bool = False
    prompt_lab_v2_student_flow: bool = False
    full_journey_preview: bool = False
    team_testing: bool = False
    discovery_preview_state: Path | None = None
    t04_tutor_preview: bool = False
    t04_local_model_port: int | None = Field(default=None, ge=1024, le=65535)
    t04_reviewed_rag_dir: Path | None = None
    t04_reviewed_rag_student_id: UUID | None = None
    t04_reviewed_rag_provider: Literal["local", "openai"] = "local"
    t04_reviewed_rag_embedding_port: int | None = Field(default=None, ge=1024, le=65535)
    t04_reviewed_rag_openai_key: SecretStr | None = Field(default=None, repr=False)
    t04_reviewed_rag_external_authorized: bool = False
    t04_reviewed_rag_hosted_corpus_sha256: str | None = None
    t04_reviewed_rag_hosted_questions: frozenset[str] = Field(default_factory=frozenset, repr=False)
    t04_reviewed_rag_storage_email: str | None = Field(default=None, repr=False)
    t04_reviewed_rag_storage_password: SecretStr | None = Field(default=None, repr=False)
    t04_hosted_mode: Literal["disabled", "provider", "retrieval", "reviewed"] = "disabled"
    t04_hosted_url: str | None = None
    t04_hosted_model: str | None = None
    t04_hosted_api_key: SecretStr | None = Field(default=None, repr=False)
    t14_adult_research_student_id: UUID | None = None
    t14_hosted_camera: bool = False
    t14_hosted_adult_research_student_id: UUID | None = None
    t14_hosted_runtime_dir: Path | None = None
    adaptive_classroom_bounds: dict[UUID, DifficultyBounds] = Field(default_factory=dict)
    t15_generation_version: Literal["v1", "v2"] = "v1"
    t15_provider: Literal["bank", "mock", "hosted"] = "bank"
    t15_url: str = "https://api.openai.com/v1/chat/completions"
    t15_model: str = "gpt-4.1-mini"
    t15_api_key: SecretStr | None = Field(default=None, repr=False)

    @field_validator("t15_url")
    @classmethod
    def secure_t15_endpoint(cls, value: str) -> str:
        url = urlsplit(value)
        if url.scheme != "https" or not url.hostname or any(
            (url.username, url.password, url.query, url.fragment)
        ):
            raise ValueError("Expected an HTTPS completion endpoint without embedded credentials.")
        return value

    @field_validator("t04_hosted_url")
    @classmethod
    def validate_tutor_endpoint(cls, value: str | None) -> str | None:
        if value is not None:
            url = urlsplit(value)
            if (
                url.scheme != "https" or not url.hostname
                or not url.path.endswith("/chat/completions")
                or any((url.username, url.password, url.query, url.fragment))
            ):
                raise ValueError("Use a private HTTPS model configuration with a chat completions endpoint.")
        return value

    @field_validator("cv_dataset_root", "cv_model_dir")
    @classmethod
    def validate_cv_directories(cls, value: Path | None) -> Path | None:
        if value is not None and not value.is_absolute():
            raise ValueError("CV data and model directories must be absolute paths.")
        return value

    @field_validator("t04_reviewed_rag_dir")
    @classmethod
    def validate_reviewed_rag_path(cls, value: Path | None) -> Path | None:
        if value is not None and not value.is_absolute():
            raise ValueError("Use an absolute path to the private T04 research bundle.")
        return value

    @field_validator("t04_reviewed_rag_hosted_questions")
    @classmethod
    def validate_reviewed_hosted_questions(cls, value: frozenset[str]) -> frozenset[str]:
        if len(value) > 100 or any(
            not 2 <= len(question) <= 300 or question != question.strip() for question in value
        ):
            raise ValueError("Set up to 100 exact approved synthetic questions of 2 to 300 characters.")
        return value

    @field_validator("hosted_demo_school_slug")
    @classmethod
    def validate_hosted_demo_school(cls, value: str | None) -> str | None:
        if value is not None and (
            not re.fullmatch(r"synthetic-[a-z0-9]+(?:-[a-z0-9]+)*", value)
            or len(value) > 63
            or value in {"synthetic-preview", TEAM_TESTING_SCHOOL_SLUG}
        ):
            raise ValueError("Expected a dedicated synthetic hosted school slug.")
        return value

    @field_validator("hosted_demo_origin")
    @classmethod
    def validate_hosted_demo_origin(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(
            r"https://(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+[a-z0-9]+", value
        ):
            raise ValueError("Expected the exact HTTPS site origin without a trailing slash.")
        return value

    def access_key(self) -> bytes:
        value = self.t01_secret_key
        if value is None or len(key := value.get_secret_value().encode()) < 32:
            raise RuntimeError("Set LUBNA_T01_SECRET_KEY to at least 32 bytes.")
        return key

    def allows_hosted_camera_for(self, school_slug: str, account_id: UUID, username_key: str) -> bool:
        return (
            self.t14_hosted_camera
            and self.hosted_team_testing
            and school_slug == self.hosted_demo_school_slug == HOSTED_TEAM_SCHOOL_SLUG
            and account_id == self.t14_hosted_adult_research_student_id
            and username_key == TEAM_TESTING_RESEARCH_USERNAME
        )

    def allows_reviewed_rag_for(self, school_slug: str, account_id: UUID, username_key: str) -> bool:
        return (
            self.t04_reviewed_rag_student_id == account_id
            and username_key == TEAM_TESTING_RESEARCH_USERNAME
            and (
                (self.team_testing and school_slug == TEAM_TESTING_SCHOOL_SLUG)
                or (
                    self.hosted_team_testing
                    and self.t04_hosted_mode == "reviewed"
                    and school_slug == self.hosted_demo_school_slug == HOSTED_TEAM_SCHOOL_SLUG
                )
            )
        )

    @field_validator("database_url", "migration_database_url")
    @classmethod
    def validate_database_url(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None:
            try:
                url = make_url(value.get_secret_value())
            except (ArgumentError, ValueError):
                raise ValueError("Expected a PostgreSQL connection URL.") from None
            if (
                url.drivername not in {"postgresql", "postgresql+psycopg"}
                or not url.database
            ):
                raise ValueError(
                    "Expected a PostgreSQL connection URL with a database name."
                )
        return value

    def runtime_url(self) -> URL:
        return self._require_url(self.database_url, "LUBNA_DATABASE_URL")

    def migration_url(self) -> URL:
        return self._require_url(
            self.migration_database_url, "LUBNA_MIGRATION_DATABASE_URL"
        )

    def validate_team_testing_database(self) -> None:
        runtime, owner = self.runtime_url(), self.migration_url()
        if (
            runtime.host not in LOOPBACK_HOSTS
            or (runtime.host, runtime.port, runtime.database)
            != (owner.host, owner.port, owner.database)
            or not (runtime.database or "").startswith(TEAM_TESTING_DATABASE_PREFIX)
            or not runtime.username or not owner.username or runtime.username == owner.username
            or runtime.query or owner.query
        ):
            raise RuntimeError(
                "Team testing requires matching dedicated loopback databases and separate roles."
            )

    @staticmethod
    def _require_url(value: SecretStr | None, variable: str) -> URL:
        if value is None:
            raise RuntimeError(f"Set {variable} before connecting to PostgreSQL.")
        return make_url(value.get_secret_value()).set(drivername="postgresql+psycopg")
