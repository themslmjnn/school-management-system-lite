import structlog
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas import shared as auth_schemas_shared
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils.security import (
    hash_password,
    verify_password,
)
from school_management_system_lite.core.dependencies.auth import CurrentUser
from school_management_system_lite.core.email.service import send_email_in_background
from school_management_system_lite.core.email.templates.password_changed_notification import (
    send_password_changed_notification,
)
from school_management_system_lite.emails.enums import EmailType
from school_management_system_lite.users.repositories import (
    base as user_base_repository,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions

logger = structlog.get_logger(__name__)


async def logout(
    db_session: AsyncSession,
    authenticated_user: CurrentUser,
) -> None:
    user = await user_base_repository.get_by_id(db_session, authenticated_user.user_id)
    if user is None:
        raise user_exceptions.UserNotFoundError()

    user_session = await auth_session_repository.get_by_id(
        db_session, authenticated_user.session_id
    )
    if user_session is not None:
        await db_session.delete(user_session)
        await db_session.commit()

    logger.info(
        "user_logged_out",
        user_id=authenticated_user.user_id,
        session_id=authenticated_user.session_id,
    )


async def update_my_password(
    db_session: AsyncSession,
    resend_client: AsyncClient | None,
    user_id: int,
    payload: auth_schemas_shared.UpdateMyPassword,
) -> None:
    user = await user_base_repository.get_by_id(db_session, user_id)
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.password_hash is None:
        raise auth_exceptions.InvalidPasswordError()

    is_current_password_valid = await verify_password(
        payload.current_password, user.password_hash
    )

    if not is_current_password_valid:
        logger.warning(
            "password_change_denied",
            denial_reason="incorrect_current_password",
            user_id=user_id,
            method="self_service",
        )

        raise auth_exceptions.IncorrectCurrentPasswordError()

    if payload.current_password == payload.new_password:
        raise auth_exceptions.SamePasswordError()

    new_password_hash = await hash_password(payload.new_password)

    user.password_hash = new_password_hash

    user_session = await auth_session_repository.get_by_user_id(db_session, user_id)

    user_session.access_token_version += 1
    user_session.refresh_token_hash = None
    user_session.refresh_token_expires_at = None

    user_email = user.email

    await db_session.commit()

    send_email_in_background(
        send_password_changed_notification(resend_client, user_email),
        email_type=EmailType.PASSWORD_CHANGED_NOTIFICATION,
    )

    logger.info(
        "password_changed",
        user_id=user_id,
        method="self_service",
    )
