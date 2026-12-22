from typing import Annotated

from fastapi import APIRouter, Depends, Path, Request, Response, status

from school_management_system_lite.auth.services import (
    system_admin as auth_service_admin,
)
from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.dependencies.auth import require_system_admin
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Auth Module - System Admin"])


@router.post(
    "/admin/users/{user_id}/password-reset",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def create_password_reset_request(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    await auth_service_admin.create_password_reset_request(
        db_session, authenticated_user.user_id, user_id, settings
    )


@router.post(
    "/admin/users/{user_id}/activation-email", status_code=status.HTTP_202_ACCEPTED
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def resend_activation_email(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    authenticated_user: require_system_admin,
    user_id: Annotated[int, Path(ge=1, le=2147483647)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    await auth_service_admin.resend_activation_email(
        db_session, authenticated_user.user_id, user_id, settings
    )
