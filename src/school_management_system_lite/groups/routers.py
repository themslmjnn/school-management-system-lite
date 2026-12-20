from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from school_management_system_lite.core.dependencies.auth import (
    db_session_dep,
    require_system_admin,
)
from school_management_system_lite.core.dependencies.pagination import pagination_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.groups import schemas
from school_management_system_lite.groups.enums import GroupSortField
from school_management_system_lite.groups.services import GroupService

router = APIRouter(tags=["Groups Module - System Admin & Director"])


@router.post(
    "/admin/groups",
    response_model=schemas.GroupResponse,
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
    return await GroupService.create_group(
        db_session, authenticated_user.user_id, payload
    )


@router.get(
    "/groups",
    response_model=PaginatedResponse[schemas.GroupResponse],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_groups(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin,
    pagination: pagination_dep,
    filters: Annotated[schemas.GroupFilters, Query()],
    sort_by: GroupSortField = GroupSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await GroupService.list_groups(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.patch(
    "/{group_id}", response_model=GroupResponseDetailed, status_code=status.HTTP_200_OK
)
async def update_group(
    db_session: db_session_dep,
    group_id: Annotated[int, Path(ge=1)],
    payload: UpdateGroup,
):
    return await GroupService.update_group(db_session, group_id, payload)


@router.get(
    "/{group_id}",
    response_model=GroupResponseDetailed,
    status_code=status.HTTP_200_OK,
)
async def get_group(db_session: db_session_dep, group_id: Annotated[int, Path(ge=1)]):
    return await GroupService.get_group(db_session, group_id)
