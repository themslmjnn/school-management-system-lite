from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CreateGroupAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(max_length=10)
    academic_year: str = Field(max_length=10)
    grade_level: int = Field(ge=1, le=12)
    max_capacity: int = Field(ge=15, le=35)


class GroupResponseBase(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    academic_year: str
    grade_level: int
    max_capacity: int


class GroupResponseAdminDetailed(GroupResponseBase):
    is_archived: bool
    archived_at: datetime | None
    created_by: int | None
    created_at: datetime | None


class UpdateGroupAdmin(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(min_length=2, max_length=10, default=None)
    academic_year: str | None = Field(max_length=10, default=None)
    grade_level: int | None = Field(ge=1, le=12, default=None)
    max_capacity: int | None = Field(ge=10, le=35, default=None)


class GroupFilters(BaseModel):
    name: str | None = Field(min_length=2, max_length=10, default=None)
    academic_year: str | None = Field(max_length=10, default=None)
    grade_level: int | None = Field(ge=1, le=12, default=None)
