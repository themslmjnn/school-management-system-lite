from typing import Annotated

from fastapi import Query
from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    skip: int
    limit: int
    has_more: bool


class PaginationParams(BaseModel):
    skip: int = Field(ge=0, le=1_000, default=0)
    limit: int = Field(ge=1, le=100, default=10)


pagination_dependency = Annotated[PaginationParams, Query()]
