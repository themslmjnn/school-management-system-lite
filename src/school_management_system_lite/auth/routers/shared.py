from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.auth.schemas import shared as auth_schemas_shared
from school_management_system_lite.auth.services import (
    shared as auth_service_shared,
)
from school_management_system_lite.core.dependencies.auth import (
    authenticated_user,
)
from school_management_system_lite.core.dependencies.database import db_session_dep
from school_management_system_lite.core.dependencies.resend import resend_client_dep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Auth Module"])


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    db_session: db_session_dep,
    authenticated_user: authenticated_user,
):
    await auth_service_shared.logout(db_session, authenticated_user)


@router.patch(
    "/users/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def update_my_password(
    request: Request,
    response: Response,
    db_session: db_session_dep,
    resend_client: resend_client_dep,
    authenticated_user: authenticated_user,
    payload: auth_schemas_shared.UpdateMyPassword,
):
    await auth_service_shared.update_my_password(
        db_session, resend_client, authenticated_user.user_id, payload
    )
