from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.auth.schemas import authenticated as auth_schemas
from school_management_system_lite.auth.services import authenticated as auth_service
from school_management_system_lite.core.auth.authorization import AuthenticatedUserDep
from school_management_system_lite.core.dependencies import DBSessionDep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Auth Module - Shared"])


@router.post(
    "/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def logout(
    db_session: DBSessionDep,
    authenticated_user: AuthenticatedUserDep,
):
    await auth_service.logout(db_session, authenticated_user)


@router.patch(
    "/users/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def update_my_password(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: AuthenticatedUserDep,
    payload: auth_schemas.UpdateMyPassword,
):
    await auth_service.update_my_password(
        db_session, authenticated_user.user_id, payload
    )
