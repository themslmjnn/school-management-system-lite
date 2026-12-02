from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.core.dependencies.auth import (
    authenticated_user,
    require_system_admin_and_staff,
)
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.dependencies.resend import resend_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.users.schemas import shared as user_schemas_shared
from school_management_system_lite.users.services import shared as user_service_shared

router = APIRouter(tags=["Users Module - Shared"])


@router.get(
    "/users/me",
    response_model=user_schemas_shared.UserSelfResponseDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("20/minute", key_func=get_user_identifier)
async def get_my_profile(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    authenticated_user: require_system_admin_and_staff,
):
    return await user_service_shared.get_my_profile(
        db_session, redis_client, authenticated_user.user_id
    )


@router.post("/users/me/email", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def request_email_change(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: authenticated_user,
    payload: user_schemas_shared.UpdateMyEmail,
):
    await user_service_shared.request_email_change(
        db_session, authenticated_user.user_id, payload
    )


@router.patch(
    "/users/me/email-confirmation",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def confirm_email_change(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    resend_client: resend_client_dep,
    authenticated_user: authenticated_user,
    payload: user_schemas_shared.ConfirmEmailChange,
):
    await user_service_shared.confirm_email_change(
        db_session, redis_client, resend_client, authenticated_user.user_id, payload
    )


@router.patch(
    "/users/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def update_my_password(
    db_session: db_session_dep,
    resend_client: resend_client_dep,
    authenticated_user: authenticated_user,
    payload: user_schemas_shared.UpdateMyPassword,
):
    await user_service_shared.update_my_password(
        db_session, resend_client, authenticated_user.user_id, payload
    )
