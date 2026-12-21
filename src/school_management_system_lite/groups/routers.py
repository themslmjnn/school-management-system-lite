from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from school_management_system_lite.core.dependencies.auth import (
    db_session_dep,
    require_system_admin,
    require_system_admin_and_director,
)
from school_management_system_lite.core.dependencies.pagination import pagination_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.groups import schemas, services
from school_management_system_lite.groups.utils.enums import GroupSortField

router = APIRouter(tags=["Groups Module - System Admin & Director"])


@router.post(
    "/admin/groups",
    response_model=schemas.GroupResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    payload: schemas.CreateGroupAdmin,
):
    return await services.create_group(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
    )


@router.get(
    "/groups",
    response_model=PaginatedResponse[schemas.GroupResponseBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_groups(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin_and_director,
    pagination: pagination_dep,
    filters: Annotated[schemas.GroupFilters, Query()],
    sort_by: GroupSortField = GroupSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await services.list_groups(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/groups/{group_id}",
    response_model=schemas.GroupResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    _authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await services.get_group(db_session, redis_client, group_id)


@router.patch("/admin/groups/{group_id}", status_code=status.HTTP_204_NO_CONTENT)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
    payload: schemas.UpdateGroupAdmin,
):
    await services.update_group(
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
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.archive_group(
        db_session,
        actor_id=authenticated_user.user_id,
        group_id=group_id,
    )


@router.patch(
    "/admin/groups/{group_id}/restore", status_code=status.HTTP_204_NO_CONTENT
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def restore_group(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    group_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.restore_group(
        db_session, actor_id=authenticated_user.user_id, group_id=group_id
    )
