from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from school_management_system_lite.core.dependencies.auth import (
    require_system_admin,
    require_system_admin_and_director,
)
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.dependencies.pagination import pagination_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.subjects import schemas, services
from school_management_system_lite.subjects.utils.enums import SubjectSortField

router = APIRouter(tags=["Subjects Module - System Admin & Director"])


@router.post(
    "/groups",
    response_model=schemas.SubjectResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    payload: schemas.CreateSubjectAdmin,
):
    return await services.create_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
    )


@router.get(
    "/subjects",
    response_model=PaginatedResponse[schemas.SubjectResponseBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_subjects(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin_and_director,
    pagination: pagination_dep,
    filters: Annotated[schemas.SubjectFilters, Query()],
    sort_by: SubjectSortField = SubjectSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await services.list_subjects(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/subjects/{subject_id}",
    response_model=schemas.SubjectResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    _authenticated_user: require_system_admin,
    subject_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await services.get_subject(db_session, redis_client, subject_id)


@router.patch(
    "/admin/subjects/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    subject_id: Annotated[int, Path(ge=1)],
    payload: schemas.UpdateSubjectAdmin,
):
    return await services.update_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
        payload=payload,
    )


@router.patch(
    "/admins/subjects/{subject_id}/archive", status_code=status.HTTP_204_NO_CONTENT
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def archive_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    subject_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.archive_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
    )


@router.patch(
    "/admins/subjects/{subject_id}/restore", status_code=status.HTTP_204_NO_CONTENT
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def restore_subject(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    subject_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await services.restore_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
    )


@router.get(
    "", response_model=Sequence[SubjectResponseBase], status_code=status.HTTP_200_OK
)
async def get_subjects(db_session: db_session_dep):
    return await SubjectService.get_subjects(db_session)


@router.get(
    "/{subject_id}",
    response_model=SubjectResponseDetailed,
    status_code=status.HTTP_200_OK,
)
async def get_subject(
    db_session: db_session_dep, subject_id: Annotated[int, Path(ge=1)]
):
    return await SubjectService.get_subject(db_session, subject_id)
