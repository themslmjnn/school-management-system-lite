from typing import Annotated

from fastapi import APIRouter, Query, Request, Response, status

from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import (
    DBSessionDep,
    IntIdPathDep,
    PaginationDep,
    RedisClientDep,
)
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.groups import schemas as group_schemas
from school_management_system_lite.groups import services as group_service
from school_management_system_lite.groups.utils.enums import GroupSortField

router = APIRouter(tags=["Groups Module - System Admin & Director"])


@router.post(
    "/admin/groups",
    response_model=group_schemas.GroupResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    payload: group_schemas.CreateGroupAdmin,
):
    return await group_service.create_group(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
    )


@router.get(
    "/groups",
    response_model=PaginatedResponse[group_schemas.GroupResponseBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_groups(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: SystemAdminDep,
    pagination: PaginationDep,
    filters: Annotated[group_schemas.GroupFilters, Query()],
    sort_by: GroupSortField = GroupSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await group_service.list_groups(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/groups/{group_id}",
    response_model=group_schemas.GroupResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    _authenticated_user: SystemAdminDep,
    group_id: IntIdPathDep,
):
    return await group_service.get_group(db_session, redis_client, group_id)


@router.patch("/admin/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    group_id: IntIdPathDep,
    payload: group_schemas.UpdateGroupAdmin,
):
    await group_service.update_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
        payload=payload,
    )


@router.patch(
    "/admin/groups/{group_id}/archive",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def archive_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    group_id: IntIdPathDep,
):
    await group_service.archive_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
    )


@router.patch(
    "/admin/groups/{group_id}/restore",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def restore_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    group_id: IntIdPathDep,
):
    await group_service.restore_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
    )
