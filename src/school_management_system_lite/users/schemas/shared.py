from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from school_management_system_lite.users.utils.validators import validate_email


class UserSelfResponseDetailed(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    first_name: str
    last_name: str
    middle_name: str | None
    date_of_birth: date
    address: str | None
    phone_number: str
    email: str
    created_at: datetime


class UpdateMyEmail(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_email: str = Field(max_length=50)

    @field_validator("new_email")
    @classmethod
    def _validate_email(cls, new_email: str) -> str:
        return validate_email(new_email)


class ConfirmEmailChange(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email_change_token: str
