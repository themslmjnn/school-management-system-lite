from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.core.auth.authorization import AuthenticatedUserDep
from school_management_system_lite.core.dependencies import (
    DBSessionDep,
    RedisClientDep,
    SettingsDep,
)
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.users.schemas import authenticated as user_schemas
from school_management_system_lite.users.services import authenticated as user_service

router = APIRouter(tags=["Users Module - Authenticated Users"])


@router.get(
    "/users/me",
    response_model=user_schemas.UserSelfResponseDetailed,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("10/minute", key_func=get_user_identifier)
async def get_my_profile(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    authenticated_user: AuthenticatedUserDep,
):
    return await user_service.get_my_profile(
        db_session,
        redis_client,
        authenticated_user.user_id,
    )


@router.post("/users/me/email", status_code=status.HTTP_202_ACCEPTED)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def request_email_change(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: AuthenticatedUserDep,
    payload: user_schemas.RequestEmailChange,
    settings: SettingsDep,
):
    await user_service.request_email_change(
        db_session,
        authenticated_user.user_id,
        payload,
        settings,
    )


@router.patch(
    "/users/me/email-confirmation",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("3/minute")
async def confirm_email_change(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    payload: user_schemas.ConfirmEmailChange,
):
    await user_service.confirm_email_change(db_session, redis_client, payload)
