from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from school_management_system_lite.auth.utils.validators import validate_password


class LoginResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"]


class ActivateAccount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    activation_token: str
    new_password: str = Field(max_length=100)
    confirm_password: str = Field(max_length=100)

    @field_validator("new_password", "confirm_password")
    @classmethod
    def _validate_password_strength(cls, password: str) -> str:
        return validate_password(password)

    @model_validator(mode="after")
    def _validate_passwords_match(self) -> "ActivateAccount":  # noqa: UP037
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")

        return self


class ForgotPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str


class ResetPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reset_password_token: str
    new_password: str = Field(max_length=100)
    confirm_password: str = Field(max_length=100)

    @field_validator("new_password", "confirm_password")
    @classmethod
    def _validate_password_strength(cls, password: str) -> str:
        return validate_password(password)

    @model_validator(mode="after")
    def _validate_passwords_match(self) -> "ResetPassword":  # noqa: UP037
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")

        return self
