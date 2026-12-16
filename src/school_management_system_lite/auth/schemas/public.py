from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from school_management_system_lite.auth.utils.validators import validate_password


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ActivateAccount(BaseModel):
    activation_token: str
    new_password: str = Field(min_length=8, max_length=100)
    confirm_password: str = Field(min_length=8, max_length=100)

    @field_validator("new_password")
    @classmethod
    def _validate_password_strength(cls, new_password: str) -> str:
        return validate_password(new_password)

    @model_validator(mode="after")
    def _validate_passwords_match(self) -> "ActivateAccount":  # noqa: UP037
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")

        return self


class ForgotPassword(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str


class ResetPassword(BaseModel):
    reset_password_token: str
    new_password: str
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def _validate_password_strength(cls, new_password: str) -> str:
        return validate_password(new_password)

    @model_validator(mode="after")
    def _validate_passwords_match(self) -> "ResetPassword":  # noqa: UP037
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match")

        return self
