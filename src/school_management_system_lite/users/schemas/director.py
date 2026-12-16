from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from school_management_system_lite.core.utils.validators import (
    reject_control_characters,
)
from school_management_system_lite.users.utils.enums import UserStatus


class UserResponseBaseDirector(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    first_name: str
    last_name: str
    middle_name: str | None
    phone_number: str
    status: UserStatus


class UserFiltersDirector(BaseModel):
    first_name: str | None = Field(min_length=3, max_length=20, default=None)
    last_name: str | None = Field(min_length=3, max_length=20, default=None)
    phone_number: str | None = Field(min_length=3, max_length=20, default=None)

    @field_validator("first_name", "last_name", mode="before")
    @classmethod
    def _collapse_whitespace(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())

        return value

    @field_validator("phone_number", mode="before")
    @classmethod
    def _remove_whitespace(cls, value: object) -> object:
        if isinstance(value, str):
            return "".join(value.split())

        return value

    @field_validator("first_name", "last_name", "phone_number", mode="after")
    @classmethod
    def _reject_control_characters(
        cls, value: str | None, info: ValidationInfo
    ) -> str | None:
        if value is None:
            return value

        return reject_control_characters(value, str(info.field_name))
