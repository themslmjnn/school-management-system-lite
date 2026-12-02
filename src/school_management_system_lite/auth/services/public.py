import structlog
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas.public import LoginResponse
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils import tokens as auth_tokens
from school_management_system_lite.auth.utils.helpers import (
    normalize_email,
    normalize_user_agent,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.users.repositories import (
    base as user_base_repository,
)
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


async def login(
    db_session: AsyncSession,
    form_data: OAuth2PasswordRequestForm,
    ip_address: str | None,
    user_agent: str | None,
) -> LoginResponse:
    settings = get_settings()

    user = await user_base_repository.get_by_email(
        db_session, email=normalize_email(form_data.username)
    )
    if user is None:
        await verify_password(form_data.password, hashed_password=None)

        logger.warning(
            "login_failed",
            failure_reason="user_not_found",
        )

        raise auth_exceptions.InvalidCredentialsError()

    if not await verify_password(form_data.password, user.password_hash):
        logger.warning(
            "login_failed",
            failure_reason="incorrect_password"
            if user.password_hash is not None
            else "user_password_is_not_set",
            user_id=user.id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "login_failed",
            failure_reason="account_not_activated",
            user_id=user.id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    if user.status == UserStatus.INACTIVE:
        logger.warning(
            "login_failed",
            failure_reason="account_inactive",
            user_id=user.id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    user_session = await auth_session_repository.get_by_user_id(db_session, user.id)
    if user_session is None:
        user_session = UserSession(user_id=user.id)

        db_session.add(user_session)
        await db_session.flush()

    if user_session is not None:
        user_session.access_token_version += 1
        
    user_session.ip_address = ip_address
    user_session.user_agent = normalize_user_agent(user_agent)

    access_token = auth_tokens.create_access_token(
        user_id=user.id,
        role=user.role,
        session_id=user_session.id,
        access_token_version=user_session.access_token_version,
        settings=settings,
    )

    await db_session.commit()

    logger.info(
        "user_logged_in",
        user_id=user.id,
        role=user.role,
        session_id=user_session.id,
    )

    return LoginResponse(access_token=access_token, token_type="bearer")
