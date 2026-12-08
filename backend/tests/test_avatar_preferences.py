from unittest.mock import Mock
from uuid import uuid4

import pytest
from sqlalchemy.orm import Session

from app.database.models import StudentProfile
from app.schemas.access import Avatar
from app.services.access_errors import AccessError
from app.services.profiles import _write_avatar


def test_legacy_selections_and_visor_are_preserved():
    profile = StudentProfile(
        school_id=uuid4(), student_id=uuid4(), visor_color="#233951"
    )
    db = Mock(spec=Session)
    db.scalars.return_value = ["glasses", "crown", "antenna", "bowtie", "star"]
    avatar = Avatar(
        body="#ffffff",
        light="#ffc9a0",
        eye="#a6e1ce",
        accessories=["glasses", "crown", "antenna", "bowtie"],
        fly=False,
    )
    with pytest.raises(AccessError) as error:
        _write_avatar(db, profile, avatar)
    assert error.value.code == "ACCESSORY_LIMIT"
    db.execute.assert_not_called()
    assert profile.visor_color == "#233951"

    avatar.accessories = ["glasses", "flower", "moon"]
    _write_avatar(db, profile, avatar)
    assert profile.visor_color == "#233951"
    assert profile.eye_color == "#a6e1ce"
    assert {row.accessory_key for row in db.add_all.call_args.args[0]} == set(
        avatar.accessories
    )

    avatar.visor = "#56314b"
    _write_avatar(db, profile, avatar)
    assert profile.visor_color == "#56314b"
