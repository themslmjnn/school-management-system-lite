from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, Response, status

from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.dependencies.pagination import pagination_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import service as email_admin_service
from school_management_system_lite.emails.schemas import (
    EmailFiltersAdmin,
    EmailResponseAdminBase,
    EmailResponseAdminDetailed,
)
from school_management_system_lite.emails.utils.enums import EmailSortField

router = APIRouter(tags=["Emails Module - System Admin"])


@router.get(
    "/admin/emails",
    response_model=PaginatedResponse[EmailResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute", key_func=get_user_identifier)
async def list_emails(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    _authenticated_user: require_system_admin,
    pagination: pagination_dep,
    filters: Annotated[EmailFiltersAdmin, Query()],
    sort_by: EmailSortField = EmailSortField.CREATED_AT,
    order: OrderBy = OrderBy.DESC,
):
    return await email_admin_service.list_emails(
        db_session,
        skip=pagination.skip,
        limit=pagination.limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/admin/emails/{email_id}",
    response_model=EmailResponseAdminDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_email(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    _authenticated_user: require_system_admin,
    email_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    return await email_admin_service.get_email(db_session, redis_client, email_id)


@router.post(
    "/admin/emails/{email_id}/retry",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def retry_failed_email(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    email_id: Annotated[int, Path(ge=1, le=2147483647)],
):
    await email_admin_service.retry_failed_email(
        db_session, actor_id=authenticated_user.user_id, email_id=email_id
    )
