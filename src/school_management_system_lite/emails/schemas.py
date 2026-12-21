from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

from school_management_system_lite.core.utils.validators import (
    reject_control_characters,
)
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType


class EmailResponseAdminBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_email: str
    subject: str
    email_type: EmailType
    status: EmailStatus


class EmailResponseAdminDetailed(EmailResponseAdminBase):
    retry_count: int
    max_retries: int
    scheduled_for: datetime
    sent_at: datetime | None
    triggered_by: int | None


class EmailFiltersAdmin(BaseModel):
    recipient_email: str | None = Field(min_length=3, max_length=20, default=None)
    subject: str | None = Field(min_length=5, max_length=30, default=None)
    email_type: EmailType | None = Field(default=None)
    status: EmailStatus | None = Field(default=None)

    @field_validator("recipient_email", "subject", mode="before")
    @classmethod
    def _collapse_whitespace(cls, value: object) -> object:
        if isinstance(value, str):
            return " ".join(value.split())

        return value

    @field_validator("recipient_email", "subject", mode="after")
    @classmethod
    def _reject_control_characters(
        cls, value: str | None, info: ValidationInfo
    ) -> str | None:
        if value is None:
            return value

        return reject_control_characters(value, str(info.field_name))
