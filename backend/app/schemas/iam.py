from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

RegionLevel = Literal["CITY", "DISTRICT", "VILLAGE", "RW", "RT"]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class UserCreate(StrictInput):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=200)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value):
        return value.lower()


class UserPatch(StrictInput):
    display_name: str | None = Field(default=None, min_length=1, max_length=200)
    active: bool | None = None


class AssignmentCreate(StrictInput):
    role_code: str = Field(max_length=64)
    region_id: UUID | None = None


class AssignmentPatch(StrictInput):
    active: bool


class RegionCreate(StrictInput):
    parent_id: UUID | None = None
    level: RegionLevel
    code: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$")
    name: str = Field(min_length=1, max_length=200)


class RegionPatch(StrictInput):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    code: str | None = Field(
        default=None, min_length=1, max_length=64, pattern=r"^[A-Za-z0-9_.-]+$"
    )
    parent_id: UUID | None = None
    active: bool | None = None


def region_data(region):
    return {
        key: getattr(region, key) for key in ("id", "parent_id", "level", "code", "name", "active")
    }


def user_data(user):
    return {key: getattr(user, key) for key in ("id", "email", "display_name", "active")}
