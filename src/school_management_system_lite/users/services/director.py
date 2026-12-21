from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.schemas import (
    director as user_schemas_director,
)
from school_management_system_lite.users.utils.constants import (
    STUDENT_ROLE,
    TEACHER_ROLE,
)
from school_management_system_lite.users.utils.enums import UserSortField


async def list_teachers(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: user_schemas_director.UserFiltersDirector,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse:
    teachers, total = await user_base_repository.list_users(
        db_session,
        allowed_roles=TEACHER_ROLE,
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
) -> PaginatedResponse:
    students, total = await user_base_repository.list_users(
        db_session,
        allowed_roles=STUDENT_ROLE,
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
