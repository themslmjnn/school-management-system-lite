from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Request, Response, status

from school_management_system_lite.core.dependencies.auth import (
    db_session_dep,
    require_system_admin,
)
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.groups import schemas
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
    "", response_model=Sequence[GroupResponseBase], status_code=status.HTTP_200_OK
)
async def get_groups(db_session: db_session_dep):
    return await GroupService.get_groups(db_session)


@router.get(
    "/{group_id}",
    response_model=GroupResponseDetailed,
    status_code=status.HTTP_200_OK,
)
async def get_group(db_session: db_session_dep, group_id: Annotated[int, Path(ge=1)]):
    return await GroupService.get_group(db_session, group_id)
