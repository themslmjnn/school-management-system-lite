from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from school_management_system_lite.auth.schemas import public as auth_schemas
from school_management_system_lite.auth.services import public as auth_service
from school_management_system_lite.core.dependencies import (
    DBSessionDep,
    RedisClientDep,
    SettingsDep,
)
from school_management_system_lite.core.limiter import limiter

router = APIRouter(tags=["Auth Module - Public"])


@router.post(
    "/auth/login",
    response_model=auth_schemas.LoginResponse,
    status_code=status.HTTP_200_OK,
)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: SettingsDep,
):
    return await auth_service.login(
        db_session,
        form_data=form_data,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("User-Agent"),
        settings=settings,
    )


@router.post(
    "/auth/activate",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("3/minute")
async def activate_account(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    redis_client: RedisClientDep,
    payload: auth_schemas.ActivateAccount,
):
    return await auth_service.activate_account(db_session, redis_client, payload)


@router.post(
    "/auth/forgot-password",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    payload: auth_schemas.ForgotPassword,
    settings: SettingsDep,
):
    await auth_service.forgot_password(db_session, payload, settings)


@router.post(
    "/auth/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("3/minute")
async def reset_password(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    payload: auth_schemas.ResetPassword,
):
    await auth_service.reset_password(db_session, payload)
