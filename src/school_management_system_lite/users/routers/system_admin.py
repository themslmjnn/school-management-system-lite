from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import (
    DBSessionDep,
    IntIdPathDep,
    PaginationDep,
    RedisClientDep,
    SettingsDep,
)
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas import (
    system_admin as user_schemas,
)
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils.enums import UserSortField

router = APIRouter(tags=["Users Module - System Admin"])


@router.post(
    "/admin/users",
    response_model=user_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_user(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    payload: user_schemas.CreateUserAdmin,
    settings: SettingsDep,
):
    return await user_service.create_user(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
        settings=settings,
    )


@router.get(
    "/admin/users/staff",
    response_model=PaginatedResponse[user_schemas.UserResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_staff_members(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: SystemAdminDep,
    pagination: PaginationDep,
    filters: Annotated[user_schemas.UserFiltersAdmin, Query()],
    sort_by: UserSortField = UserSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await user_service.list_staff_members(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/users/staff/{user_id}",
    response_model=user_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_staff_member(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    _authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    return await user_service.get_staff_member(db_session, redis_client, user_id)


@router.get(
    "/admin/users/students",
    response_model=PaginatedResponse[user_schemas.StudentResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_students(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: SystemAdminDep,
    pagination: PaginationDep,
    filters: Annotated[user_schemas.UserFiltersAdmin, Query()],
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


@router.get(
    "/admin/users/students/{user_id}",
    response_model=user_schemas.UserResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_student(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    _authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    return await user_service.get_student(db_session, redis_client, user_id)


@router.patch(
    "/admin/users/{user_id}/identity",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_user_identity(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    payload: user_schemas.UpdateUserIdentityAdmin,
):
    return await user_service.update_user_identity(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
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
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    payload: user_schemas.UpdateUserEmailAdmin,
):
    return await user_service.update_user_email(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        payload=payload,
    )


@router.patch(
    "/admin/users/{user_id}/account/deactivate",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def deactivate_user_account(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    await user_service.deactivate_user_account(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
    )


@router.patch(
    "/admin/users/{user_id}/account/reactivate",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def reactivate_user_account(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    settings: SettingsDep,
):
    await user_service.reactivate_user_account(
        db_session,
        redis_client,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        settings=settings,
    )
