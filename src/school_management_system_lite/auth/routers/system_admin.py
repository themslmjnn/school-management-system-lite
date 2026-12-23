from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.auth.services import (
    system_admin as auth_service,
)
from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import (
    DBSessionDep,
    IntIdPathDep,
    SettingsDep,
)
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
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    settings: SettingsDep,
):
    await auth_service.create_password_reset_request(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        settings=settings,
    )


@router.post(
    "/admin/users/{user_id}/activation-email",
    status_code=status.HTTP_202_ACCEPTED,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def resend_activation_email(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    settings: SettingsDep,
):
    await auth_service.resend_activation_email(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        settings=settings,
    )
