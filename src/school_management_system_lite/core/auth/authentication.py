from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import OAuth2PasswordBearer

from school_management_system_lite.auth.repositories import (
    session as session_repository,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils import tokens as auth_tokens
from school_management_system_lite.core.dependencies import DBSessionDep
from school_management_system_lite.users.repositories import user as user_repository
from school_management_system_lite.users.utils.enums import UserRole, UserStatus

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login", auto_error=False)


@dataclass
class CurrentUser:
    user_id: int
    role: UserRole
    session_id: int


async def authenticate_user(
    request: Request,
    db_session: DBSessionDep,
    access_token: Annotated[str | None, Depends(oauth2_scheme)],
) -> CurrentUser:
    if access_token is None:
        raise auth_exceptions.InvalidAccessTokenError()

    try:
        payload = auth_tokens.decode_access_token(
            access_token=access_token, settings=request.app.state.settings
        )

        user_id = int(payload["sub"])
        role = UserRole(payload["role"])
        session_id = int(payload["session_id"])
        access_token_version = int(payload["atv"])

    except ValueError, TypeError, KeyError:
        raise auth_exceptions.InvalidAccessTokenError()

    user_session = await session_repository.get_by_id(db_session, session_id)
    if user_session is None:
        raise auth_exceptions.InvalidAccessTokenError(
            detail="Session not found or has been revoked"
        )

    user = await user_repository.get_by_id(db_session, user_id=user_id)
    if user is None:
        raise auth_exceptions.InvalidAccessTokenError()

    if user_session.user_id != user_id:
        raise auth_exceptions.InvalidAccessTokenError()

    if user_session.access_token_version != access_token_version:
        raise auth_exceptions.InvalidAccessTokenError()

    if user.status == UserStatus.INACTIVE:
        raise auth_exceptions.AccountInactiveError()

    current_user = CurrentUser(
        user_id=user_id,
        role=role,
        session_id=session_id,
    )

    request.state.user_id = user_id

    return current_user


AuthenticatedUserDep = Annotated[CurrentUser, Depends(authenticate_user)]
