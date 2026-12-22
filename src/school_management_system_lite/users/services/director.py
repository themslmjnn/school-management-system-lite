from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.schemas import (
    director as user_schemas_director,
)
from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils.enums import UserSortField


async def list_teachers(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: user_schemas_director.UserFiltersDirector,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse[User]:
    teachers, total = await user_repository.list_users(
        db_session,
        allowed_roles=user_constants.TEACHER_ROLE,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=teachers,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )


async def list_students(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: user_schemas_director.UserFiltersDirector,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse[User]:
    students, total = await user_repository.list_users(
        db_session,
        allowed_roles=user_constants.STUDENT_ROLE,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=students,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )
