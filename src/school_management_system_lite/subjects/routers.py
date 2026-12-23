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
from school_management_system_lite.subjects import schemas as subject_schemas
from school_management_system_lite.subjects import services as subject_service
from school_management_system_lite.subjects.utils.enums import SubjectSortField

router = APIRouter(tags=["Subjects Module - System Admin & Director"])


@router.post(
    "/groups",
    response_model=subject_schemas.SubjectResponseAdminDetailed,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def create_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    payload: subject_schemas.CreateSubjectAdmin,
):
    return await subject_service.create_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        payload=payload,
    )


@router.get(
    "/subjects",
    response_model=PaginatedResponse[subject_schemas.SubjectResponseBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_subjects(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: SystemAdminDep,
    pagination: PaginationDep,
    filters: Annotated[subject_schemas.SubjectFilters, Query()],
    sort_by: SubjectSortField = SubjectSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await subject_service.list_subjects(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/subjects/{subject_id}",
    response_model=subject_schemas.SubjectResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    _authenticated_user: SystemAdminDep,
    subject_id: IntIdPathDep,
):
    return await subject_service.get_subject(db_session, redis_client, subject_id)


@router.patch(
    "/admin/subjects/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def update_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    subject_id: IntIdPathDep,
    payload: subject_schemas.UpdateSubjectAdmin,
):
    return await subject_service.update_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
        payload=payload,
    )


@router.patch(
    "/admins/subjects/{subject_id}/archive",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def archive_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    subject_id: IntIdPathDep,
):
    await subject_service.archive_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
    )


@router.patch(
    "/admins/subjects/{subject_id}/restore",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def restore_subject(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    subject_id: IntIdPathDep,
):
    await subject_service.restore_subject(
        db_session,
        actor_id=authenticated_user.user_id,
        subject_id=subject_id,
    )
