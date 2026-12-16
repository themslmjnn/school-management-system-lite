from pydantic import BaseModel, Field

MAX_SKIP = 1_000
MAX_LIMIT = 100


class PaginatedResponse[T](BaseModel):
    items: list[T]
    total: int
    skip: int
    limit: int
    has_more: bool


class PaginationParams(BaseModel):
    skip: int = Field(ge=0, le=MAX_SKIP, default=0)
    limit: int = Field(ge=1, le=MAX_LIMIT, default=10)
