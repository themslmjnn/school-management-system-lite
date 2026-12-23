from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateSubjectAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=5, max_length=100)
    code: str = Field(min_length=3, max_length=20)
    description: str | None = Field(max_length=500, default=None)


class SubjectResponseBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str


class SubjectResponseAdminDetailed(SubjectResponseBase):
    description: str | None
    is_archived: bool
    archived_at: datetime | None
    created_by: int | None
    created_at: datetime


class UpdateSubjectAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(min_length=5, max_length=100, default=None)
    code: str | None = Field(min_length=3, max_length=20, default=None)
    description: str | None = Field(max_length=500, default=None)


class SubjectFilters(BaseModel):
    name: str | None = Field(min_length=2, max_length=10, default=None)
    code: str | None = Field(min_length=2, max_length=10, default=None)
