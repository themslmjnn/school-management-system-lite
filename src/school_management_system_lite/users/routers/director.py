from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from school_management_system_lite.core.auth.authorization import DirectorDep
from school_management_system_lite.core.dependencies import DBSessionDep, PaginationDep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas import (
    director as user_schemas,
)
from school_management_system_lite.users.services import (
    director as user_service,
)
from school_management_system_lite.users.utils.enums import UserSortField

router = APIRouter(tags=["Users Module - Director"])


@router.get(
    "/director/users/teachers",
    response_model=PaginatedResponse[user_schemas.UserResponseDirectorBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_teachers(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: DirectorDep,
    pagination: PaginationDep,
    filters: Annotated[user_schemas.UserFiltersDirector, Query()],
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await user_service.list_teachers(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/director/users/students",
    response_model=PaginatedResponse[user_schemas.UserResponseDirectorBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_students(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: DirectorDep,
    pagination: PaginationDep,
    filters: Annotated[user_schemas.UserFiltersDirector, Query()],
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await user_service.list_students(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )
