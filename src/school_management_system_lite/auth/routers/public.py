from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from school_management_system_lite.auth.schemas.public import (
    ActivateAccount,
    ForgotPassword,
    LoginResponse,
    ResetPassword,
)
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.dependencies.redis import redis_client_dep
from school_management_system_lite.core.limiter import limiter

router = APIRouter(tags=["Auth Module - Public"])


@router.post(
    "/auth/login", response_model=LoginResponse, status_code=status.HTTP_200_OK
)
@limiter.limit("5/minute")
async def login(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    form_data: Annotated[OAuth2PasswordRequestForm, Depends()],
    settings: Annotated[Settings, Depends(get_settings)],
):
    return await auth_service_public.login(
        db_session,
        form_data,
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
    db_session: db_session_dep,
    redis_client: redis_client_dep,
    payload: ActivateAccount,
):
    return await auth_service_public.activate_account(db_session, redis_client, payload)


@router.post(
    "/auth/forgot-password",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute")
async def forgot_password(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    payload: ForgotPassword,
    settings: Annotated[Settings, Depends(get_settings)],
):
    await auth_service_public.forgot_password(db_session, payload, settings)


@router.post(
    "/auth/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("3/minute")
async def reset_password(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    payload: ResetPassword,
):
    await auth_service_public.reset_password(db_session, payload)
