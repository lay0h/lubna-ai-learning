from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

Role = Literal["student", "teacher"]
Username = Annotated[str, StringConstraints(min_length=1, max_length=80)]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-f]{6}$")]
Accessory = Literal[
    "glasses",
    "crown",
    "antenna",
    "bowtie",
    "star",
    "flower",
    "heart",
    "leaf",
    "headband",
    "moon",
]
Interest = Literal[
    "art_design",
    "science",
    "nature",
    "space",
    "robotics",
    "stories",
    "sports",
    "puzzles",
]
Activity = Literal["hands_on", "pictures", "stories", "challenges"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class SignIn(Input):
    role: Role
    username: Username
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class RegisterStudent(Input):
    username: Username
    password: Annotated[SecretStr, Field(min_length=1, max_length=128)]
    classroom_code: Annotated[SecretStr, Field(min_length=1, max_length=128)]


class ClassroomView(BaseModel):
    id: UUID
    display_name: str


class ClassroomList(BaseModel):
    items: list[ClassroomView]


class SessionView(BaseModel):
    account_id: UUID
    role: Role
    display_name: str
    classroom: ClassroomView
    membership_id: UUID
    expires_at: datetime


class IssuedSession(SessionView):
    session_token: str
    token_type: Literal["Bearer"] = "Bearer"


class SwitchClassroom(Input):
    classroom_id: UUID


class Avatar(Input):
    body: Color
    light: Color
    eye: Color
    visor: Color | None = None
    accessories: list[Accessory] = Field(max_length=5)
    fly: bool


class Onboarding(Input):
    avatar: Avatar
    interests: list[Interest] = Field(max_length=8)
    preferred_activity: Activity | None


class ProfileView(Onboarding):
    onboarding_completed_at: datetime | None
    version: int


class FieldError(BaseModel):
    field: str
    code: str


class Problem(BaseModel):
    type: str
    title: str
    status: int
    code: str
    errors: list[FieldError]
