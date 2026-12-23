from pydantic import BaseModel, Field, field_validator, model_validator

from school_management_system_lite.auth.utils.validators import validate_password


class UpdateMyPassword(BaseModel):
    current_password: str = Field(max_length=100)
    new_password: str = Field(min_length=8, max_length=100)

    @field_validator("new_password")
    @classmethod
    def _validate_password_strength(cls, v: str) -> str:
        return validate_password(v)

    @model_validator(mode="after")
    def _validate_passwords_differ(self) -> "UpdateMyPassword":  # noqa: UP037
        if self.current_password == self.new_password:
            raise ValueError("New password must differ from current password")

        return self
