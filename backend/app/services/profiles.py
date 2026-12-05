from datetime import UTC, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.models import StudentAvatarAccessory, StudentInterest, StudentProfile
from app.schemas.access import Avatar, Onboarding, ProfileView
from app.services.access import Principal
from app.services.access_errors import AccessError


def _load(db: Session, principal: Principal, *, write: bool = False) -> StudentProfile:
    profile = db.scalar(
        select(StudentProfile)
        .where(
            StudentProfile.school_id == principal.membership.school_id,
            StudentProfile.student_id == principal.account.id,
        )
        .with_for_update(read=not write)
    )
    if profile is None:
        raise AccessError(404, "PROFILE_NOT_FOUND", "Student profile not found.")
    return profile


def _accessories(db: Session, profile: StudentProfile) -> list[str]:
    return list(
        db.scalars(
            select(StudentAvatarAccessory.accessory_key)
            .where(
                StudentAvatarAccessory.school_id == profile.school_id,
                StudentAvatarAccessory.student_id == profile.student_id,
            )
            .order_by(StudentAvatarAccessory.accessory_key)
        )
    )


def _view(db: Session, profile: StudentProfile) -> ProfileView:
    interests = db.scalars(
        select(StudentInterest.interest_key)
        .where(
            StudentInterest.school_id == profile.school_id,
            StudentInterest.student_id == profile.student_id,
        )
        .order_by(StudentInterest.interest_key)
    ).all()
    return ProfileView(
        avatar=Avatar(
            body=profile.body_color,
            light=profile.light_color,
            eye=profile.eye_color,
            visor=profile.visor_color,
            accessories=_accessories(db, profile),
            fly=profile.fly_enabled,
        ),
        interests=interests,
        preferred_activity=profile.preferred_activity_key,
        onboarding_completed_at=(
            profile.onboarding_completed_at.astimezone(UTC)
            if profile.onboarding_completed_at is not None
            else None
        ),
        version=profile.version,
    )


def get_profile(db: Session, principal: Principal) -> ProfileView:
    return _view(db, _load(db, principal))


def profile_etag(version: int) -> str:
    return f'"profile-{version}"'


def _check_version(profile: StudentProfile, expected: str | None) -> None:
    if expected is None:
        raise AccessError(
            428, "PROFILE_VERSION_REQUIRED", "Load the current profile before saving."
        )
    if expected != profile_etag(profile.version):
        raise AccessError(
            412,
            "PROFILE_VERSION_MISMATCH",
            "The profile has changed. Reload before saving.",
        )


def _write_avatar(db: Session, profile: StudentProfile, avatar: Avatar) -> None:
    selected = set(avatar.accessories)
    if len(selected) != len(avatar.accessories):
        raise AccessError(
            422,
            "DUPLICATE_SELECTION",
            "Choose each accessory once.",
            field="accessories",
        )
    if len(selected) > 3:
        raise AccessError(
            422,
            "ACCESSORY_LIMIT",
            "Choose up to three accessories.",
            field="accessories",
        )
    profile.body_color = avatar.body
    profile.light_color = avatar.light
    profile.eye_color = avatar.eye
    if avatar.visor is not None:
        profile.visor_color = avatar.visor
    profile.fly_enabled = avatar.fly
    db.execute(
        delete(StudentAvatarAccessory).where(
            StudentAvatarAccessory.school_id == profile.school_id,
            StudentAvatarAccessory.student_id == profile.student_id,
        )
    )
    db.add_all(
        [
            StudentAvatarAccessory(
                school_id=profile.school_id,
                student_id=profile.student_id,
                accessory_key=key,
            )
            for key in avatar.accessories
        ]
    )


def complete_onboarding(
    db: Session,
    principal: Principal,
    data: Onboarding,
    expected: str | None,
    now: datetime,
) -> ProfileView:
    profile = _load(db, principal, write=True)
    _check_version(profile, expected)
    if profile.onboarding_completed_at is not None:
        raise AccessError(
            409, "ONBOARDING_ALREADY_COMPLETED", "Onboarding is complete."
        )
    if len(set(data.interests)) != len(data.interests):
        raise AccessError(
            422, "DUPLICATE_SELECTION", "Choose each interest once.", field="interests"
        )
    _write_avatar(db, profile, data.avatar)
    db.execute(
        delete(StudentInterest).where(
            StudentInterest.school_id == profile.school_id,
            StudentInterest.student_id == profile.student_id,
        )
    )
    db.add_all(
        [
            StudentInterest(
                school_id=profile.school_id,
                student_id=profile.student_id,
                interest_key=key,
            )
            for key in data.interests
        ]
    )
    profile.preferred_activity_key = data.preferred_activity
    profile.onboarding_completed_at = now
    profile.version += 1
    db.flush()
    return _view(db, profile)


def update_avatar(
    db: Session,
    principal: Principal,
    avatar: Avatar,
    expected: str | None,
) -> ProfileView:
    profile = _load(db, principal, write=True)
    _check_version(profile, expected)
    if profile.onboarding_completed_at is None:
        raise AccessError(
            409,
            "ONBOARDING_REQUIRED",
            "Complete onboarding before editing the saved avatar.",
        )
    _write_avatar(db, profile, avatar)
    profile.version += 1
    db.flush()
    return _view(db, profile)
