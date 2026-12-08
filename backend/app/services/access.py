import hashlib
import hmac
import re
import secrets
import unicodedata
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from functools import lru_cache
from uuid import UUID

from sqlalchemy import and_, case, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, undefer

from app.config import Settings
from app.database.models import (
    Account,
    AuthRateBucket,
    AuthSession,
    Classroom,
    ClassroomMembership,
    EnrollmentCode,
    PREVIEW_SCHOOL_SLUG,
    School,
    StudentProfile,
)
from app.schemas.access import (
    ClassroomView,
    IssuedSession,
    RegisterStudent,
    SessionView,
    SignIn,
)
from app.services.access_errors import (
    AccessError,
    access_denied,
    classroom_not_found,
    invalid_session,
)
from app.services.passwords import hash_password, verify_password

TOKEN_FORMAT = re.compile(r"[A-Za-z0-9_-]{43}")
CODE_FORMAT = re.compile(r"[A-Z0-9-]{8,64}", re.ASCII)


def username_parts(value: str) -> tuple[str, str]:
    name = unicodedata.normalize("NFKC", value.strip())
    key = name.casefold()
    if not (
        1 <= len(name) <= 80
        and len(key) <= 160
        and any(char.isalnum() for char in name)
        and all(char.isalnum() or char in "._-" for char in name)
    ):
        raise AccessError(
            422, "INVALID_USERNAME", "Enter a valid username.", field="username"
        )
    return name, key


def password_value(value: str) -> str | None:
    normalized = unicodedata.normalize("NFC", value)
    if len(normalized) > 128 or any(
        unicodedata.category(char) in {"Cc", "Cs"} for char in normalized
    ):
        return None
    return normalized


def enrollment_digest(key: bytes, school_id: UUID, code: str) -> bytes:
    return hmac.digest(key, f"enrollment:{school_id}:{code}".encode(), "sha256")


def _token_digest(token: str | None) -> bytes:
    if token is None or TOKEN_FORMAT.fullmatch(token) is None:
        raise invalid_session()
    return hashlib.sha256(token.encode("ascii")).digest()


def _invalid_code() -> AccessError:
    return AccessError(
        422,
        "INVALID_CLASSROOM_CODE",
        "The classroom code could not be used.",
        field="classroom_code",
    )


def _invalid_credentials() -> AccessError:
    return AccessError(
        401,
        "INVALID_CREDENTIALS",
        "Check your sign-in details.",
        field="password",
        headers={"WWW-Authenticate": "Bearer"},
    )


@lru_cache(maxsize=1)
def _dummy_password_hash() -> str:
    return hash_password(secrets.token_urlsafe(32))


def _school(db: Session, slug: str) -> School | None:
    return db.scalar(
        select(School)
        .where(School.slug == slug, School.disabled_at.is_(None))
        .with_for_update(read=True)
    )


def _classroom_view(room: Classroom) -> ClassroomView:
    return ClassroomView(id=room.id, display_name=room.display_name)


@dataclass(frozen=True)
class Principal:
    session: AuthSession
    membership: ClassroomMembership
    account: Account
    classroom: Classroom

    def view(self) -> SessionView:
        return SessionView(
            account_id=self.account.id,
            role=self.membership.role,
            display_name=self.account.display_name,
            classroom=_classroom_view(self.classroom),
            membership_id=self.membership.id,
            expires_at=self.session.expires_at.astimezone(UTC),
        )


def _issue(
    db: Session,
    account: Account,
    membership: ClassroomMembership,
    room: Classroom,
    now: datetime,
    expires_at: datetime,
) -> IssuedSession:
    token = secrets.token_urlsafe(32)
    record = AuthSession(
        school_id=membership.school_id,
        membership_id=membership.id,
        token_digest=_token_digest(token),
        issued_at=now,
        expires_at=expires_at,
    )
    db.add(record)
    view = Principal(record, membership, account, room).view()
    return IssuedSession(**view.model_dump(), session_token=token)


def register_student(
    db: Session,
    slug: str,
    data: RegisterStudent,
    settings: Settings,
    now: datetime,
    *,
    local_demo: bool = False,
) -> IssuedSession:
    name, username_key = username_parts(data.username)
    password = password_value(data.password.get_secret_value())
    runtime = settings.runtime_url()
    database = runtime.database or ""
    demo_policy = (
        local_demo
        and settings.local_demo_passwords
        and (
            (settings.full_journey_preview and database.startswith("lubna_preview_"))
            or (not settings.full_journey_preview and database.startswith("lubna_dev_"))
        )
        and slug == "synthetic"
        and runtime.host in {"127.0.0.1", "::1"}
        and not runtime.query
    )
    strong = password is not None and (
        len(password) >= 15
        and bool(password.strip())
        and len(set(password)) > 1
        and password.casefold() != username_key
    )
    demo = demo_policy and password is not None and bool(
        re.fullmatch(r"[A-Za-z0-9]{6,128}", password)
    )
    if (
        password is None
        or not (strong or demo)
    ):
        raise AccessError(
            422,
            "WEAK_PASSWORD",
            "Choose a passphrase of 15 to 128 characters.",
            field="password",
        )
    raw = data.classroom_code.get_secret_value().strip()
    code = raw.upper()
    if not raw.isascii() or CODE_FORMAT.fullmatch(code) is None:
        raise _invalid_code()
    school = _school(db, slug)
    if school is None:
        raise _invalid_code()
    preview_mode = bool(db.info.get("full_journey_preview"))
    if school.preview_only != preview_mode or (
        preview_mode and slug != PREVIEW_SCHOOL_SLUG
    ):
        raise _invalid_code()

    match = db.execute(
        select(Classroom, EnrollmentCode.id)
        .join(
            EnrollmentCode,
            and_(
                EnrollmentCode.school_id == Classroom.school_id,
                EnrollmentCode.classroom_id == Classroom.id,
            ),
        )
        .where(
            Classroom.school_id == school.id,
            Classroom.archived_at.is_(None),
            EnrollmentCode.code_digest
            == enrollment_digest(settings.access_key(), school.id, code),
            EnrollmentCode.revoked_at.is_(None),
            EnrollmentCode.expires_at > now,
            EnrollmentCode.created_at <= now,
            EnrollmentCode.preview_only.is_(preview_mode),
        )
        .with_for_update(read=True, of=(Classroom, EnrollmentCode))
    ).first()
    if match is None:
        raise _invalid_code()
    room, enrollment_id = match
    account = Account(
        school_id=school.id,
        role="student",
        username=name,
        username_key=username_key,
        display_name=name,
        password_hash=hash_password(password),
    )
    db.add(account)
    try:
        db.flush()
    except IntegrityError as exc:
        if exc.orig.diag.constraint_name == "uq_accounts_school_id_username_key":
            raise AccessError(
                409,
                "DUPLICATE_USERNAME",
                "This username is already in use.",
                field="username",
            ) from None
        raise
    membership = ClassroomMembership(
        school_id=school.id,
        classroom_id=room.id,
        account_id=account.id,
        role="student",
        enrollment_code_id=enrollment_id,
        joined_at=now,
    )
    db.add_all([membership, StudentProfile(school_id=school.id, student_id=account.id)])
    db.flush()
    return _issue(
        db,
        account,
        membership,
        room,
        now,
        now + timedelta(seconds=settings.session_ttl_seconds),
    )


def _memberships(db: Session, account: Account):
    return (
        select(ClassroomMembership, Classroom)
        .join(
            Classroom,
            and_(
                Classroom.school_id == ClassroomMembership.school_id,
                Classroom.id == ClassroomMembership.classroom_id,
            ),
        )
        .where(
            ClassroomMembership.school_id == account.school_id,
            ClassroomMembership.account_id == account.id,
            ClassroomMembership.role == account.role,
            ClassroomMembership.ended_at.is_(None),
            Classroom.archived_at.is_(None),
        )
        .order_by(ClassroomMembership.joined_at, ClassroomMembership.id)
    )


def sign_in(
    db: Session, slug: str, data: SignIn, settings: Settings, now: datetime
) -> IssuedSession:
    try:
        _, username_key = username_parts(data.username)
    except AccessError:
        username_key = None
    school = _school(db, slug)
    account = None
    preview_mode = bool(db.info.get("full_journey_preview"))
    preview_identity_allowed = (
        school is not None
        and school.preview_only == preview_mode
        and (not preview_mode or (slug == PREVIEW_SCHOOL_SLUG and data.role == "student"))
    )
    if school is not None and username_key is not None and preview_identity_allowed:
        account = db.scalar(
            select(Account)
            .options(undefer(Account.password_hash))
            .where(
                Account.school_id == school.id,
                Account.username_key == username_key,
                Account.role == data.role,
                Account.disabled_at.is_(None),
            )
            .with_for_update(read=True)
        )
    password = password_value(data.password.get_secret_value())
    digest = account.password_hash if account is not None else _dummy_password_hash()
    if password is None or not verify_password(password, digest) or account is None:
        raise _invalid_credentials()
    result = db.execute(
        _memberships(db, account).limit(1).with_for_update(read=True)
    ).first()
    if result is None:
        raise access_denied()
    membership, room = result
    return _issue(
        db,
        account,
        membership,
        room,
        now,
        now + timedelta(seconds=settings.session_ttl_seconds),
    )


def authenticate(
    db: Session,
    slug: str,
    token: str | None,
    now: datetime,
    *,
    role: str | None = None,
    replace: bool = False,
) -> Principal:
    digest = _token_digest(token)
    if replace:
        record = db.scalar(
            select(AuthSession.id)
            .join(School, School.id == AuthSession.school_id)
            .where(School.slug == slug, AuthSession.token_digest == digest)
            .with_for_update(of=AuthSession)
        )
        if record is None:
            raise invalid_session()
    query = (
        select(AuthSession, ClassroomMembership, Account, Classroom)
        .join(School, School.id == AuthSession.school_id)
        .join(
            ClassroomMembership,
            and_(
                ClassroomMembership.school_id == AuthSession.school_id,
                ClassroomMembership.id == AuthSession.membership_id,
            ),
        )
        .join(
            Account,
            and_(
                Account.school_id == ClassroomMembership.school_id,
                Account.id == ClassroomMembership.account_id,
                Account.role == ClassroomMembership.role,
            ),
        )
        .join(
            Classroom,
            and_(
                Classroom.school_id == ClassroomMembership.school_id,
                Classroom.id == ClassroomMembership.classroom_id,
            ),
        )
        .where(
            School.slug == slug,
            School.disabled_at.is_(None),
            AuthSession.token_digest == digest,
            AuthSession.revoked_at.is_(None),
            Account.disabled_at.is_(None),
            ClassroomMembership.ended_at.is_(None),
            Classroom.archived_at.is_(None),
        )
        .with_for_update(
            read=True, of=(AuthSession, School, ClassroomMembership, Account, Classroom)
        )
    )
    if db.info.get("full_journey_preview"):
        query = query.where(
            School.slug == PREVIEW_SCHOOL_SLUG,
            School.preview_only.is_(True),
            Account.role == "student",
            ClassroomMembership.role == "student",
        )
    else:
        query = query.where(School.preview_only.is_(False))
    result = db.execute(query).first()
    if result is None:
        raise invalid_session()
    principal = Principal(*result)
    if principal.session.expires_at <= now:
        raise AccessError(
            401,
            "SESSION_EXPIRED",
            "Your session has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if role is not None and principal.account.role != role:
        raise access_denied()
    return principal


def revoke(db: Session, slug: str, token: str | None, now: datetime) -> None:
    if token is None or TOKEN_FORMAT.fullmatch(token) is None:
        return
    record = db.scalar(
        select(AuthSession)
        .join(School, School.id == AuthSession.school_id)
        .where(School.slug == slug, AuthSession.token_digest == _token_digest(token))
        .with_for_update(of=AuthSession)
    )
    if record is not None and record.revoked_at is None:
        record.revoked_at = now


def teacher_classrooms(db: Session, principal: Principal) -> list[ClassroomView]:
    return [
        _classroom_view(room)
        for _, room in db.execute(_memberships(db, principal.account))
    ]


def switch_classroom(
    db: Session,
    principal: Principal,
    classroom_id: UUID,
    now: datetime,
) -> IssuedSession:
    target = db.execute(
        _memberships(db, principal.account)
        .where(ClassroomMembership.classroom_id == classroom_id)
        .with_for_update(read=True)
    ).first()
    if target is None:
        raise classroom_not_found()
    membership, room = target
    principal.session.revoked_at = now
    return _issue(
        db, principal.account, membership, room, now, principal.session.expires_at
    )


def count_auth_attempts(
    db: Session,
    settings: Settings,
    slug: str,
    username: str,
    ip: str,
    now: datetime,
) -> bool:
    key = settings.access_key()
    window = now.astimezone(UTC).replace(second=0, microsecond=0)
    try:
        _, identity = username_parts(username)
    except AccessError:
        identity = ""
    buckets = (
        (f"ip:{ip}", settings.auth_ip_limit),
        (f"school-user:{slug}:{identity}", settings.auth_identity_limit),
    )
    for subject, limit in buckets:
        digest = hmac.digest(key, f"rate:{subject}".encode(), "sha256")
        insert_bucket = insert(AuthRateBucket).values(
            bucket_key=digest, window_started_at=window, attempts=1
        )
        new_window = AuthRateBucket.window_started_at < window
        updated = db.scalar(
            insert_bucket.on_conflict_do_update(
                index_elements=[AuthRateBucket.bucket_key],
                set_={
                    "window_started_at": case(
                        (new_window, window), else_=AuthRateBucket.window_started_at
                    ),
                    "attempts": case(
                        (new_window, 1), else_=AuthRateBucket.attempts + 1
                    ),
                },
                where=or_(new_window, AuthRateBucket.attempts < limit),
            ).returning(AuthRateBucket.attempts)
        )
        if updated is None:
            return False
    return True
