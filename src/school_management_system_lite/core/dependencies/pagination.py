from typing import Annotated

from fastapi import Query

from school_management_system_lite.core.pagination.schemas import PaginationParams

pagination_dep = Annotated[PaginationParams, Query()]
