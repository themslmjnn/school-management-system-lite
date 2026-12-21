from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status

from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import (
    db_session_dep,
)
from school_management_system_lite.core.dependencies.pagination import pagination_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas import (
    system_admin as user_admin_schemas,
)
from school_management_system_lite.users.services import (
    system_admin as user_admin_service,
)
from school_management_system_lite.users.utils.enums import UserSortField

router = APIRouter(tags=["Users Module - System Admin"])


@router.post(
    "/admin/users",
    response_model=user_admin_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_user(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    payload: user_admin_schemas.CreateUserAdmin,
    settings: Annotated[Settings, Depends(get_settings)],
):
    return await user_admin_service.create_user(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/admin/users/staff",
    response_model=PaginatedResponse[user_admin_schemas.UserResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_staff_members(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin,
    pagination: pagination_dep,
    filters: Annotated[user_admin_schemas.UserFiltersAdmin, Query()],
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await user_admin_service.list_staff_members(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/users/staff/{user_id}",
    response_model=user_admin_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_staff_member(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    _authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await user_admin_service.get_staff_member(db_session, redis_client, user_id)


@router.get(
    "/admin/users/students",
    response_model=PaginatedResponse[user_admin_schemas.StudentResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_students(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin,
    pagination: pagination_dep,
    filters: Annotated[user_admin_schemas.UserFiltersAdmin, Query()],
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await user_admin_service.list_students(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/users/students/{user_id}",
    response_model=user_admin_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_student(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    _authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await user_admin_service.get_student(db_session, redis_client, user_id)


@router.patch(
    "/admin/users/{user_id}/identity",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_user_identity(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
    payload: user_admin_schemas.UpdateUserIdentityAdmin,
):
    return await user_admin_service.update_user_identity(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
        payload=payload,
    )


@router.patch(
    "/admin/users/{user_id}/email",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_user_email(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
    payload: user_admin_schemas.UpdateUserEmailAdmin,
):
    return await user_admin_service.update_user_email(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
        payload=payload,
    )


@router.patch(
    "/admin/users/{user_id}/account/deactivate", status_code=status.HTTP_204_NO_CONTENT
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def deactivate_user_account(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await user_admin_service.deactivate_user_account(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
    )


@router.patch(
    "/admin/users/{user_id}/account/reactivate", status_code=status.HTTP_204_NO_CONTENT
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def reactivate_user_account(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    await user_admin_service.reactivate_user_account(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        user_id=user_id,
        settings=settings,
    )
