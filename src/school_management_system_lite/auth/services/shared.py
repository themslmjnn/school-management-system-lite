import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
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
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions

logger = structlog.get_logger(__name__)


async def logout(
    db_session: AsyncSession,
    authenticated_user: CurrentUser,
) -> None:
    await auth_session_repository.increment_access_token_version(
        db_session, authenticated_user.user_id
    )

    await db_session.commit()

    logger.info(
        "user_logged_out",
        user_id=authenticated_user.user_id,
        session_id=authenticated_user.session_id,
    )


async def update_my_password(
    db_session: AsyncSession,
    user_id: int,
    payload: auth_schemas_shared.UpdateMyPassword,
) -> None:
    user = await user_base_repository.get_by_id(db_session, user_id=user_id)
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.password_hash is None:
        raise auth_exceptions.InvalidPasswordError()

    verified_password_hash = user.password_hash

    is_current_password_valid = await verify_password(
        payload.current_password, verified_password_hash
    )

    if not is_current_password_valid:
        logger.warning(
            "password_change_denied",
            user_id=user_id,
            denial_reason="incorrect_current_password",
            method="self_service",
        )

        raise auth_exceptions.IncorrectCurrentPasswordError()

    if payload.current_password == payload.new_password:
        raise auth_exceptions.SamePasswordError()

    new_password_hash = await hash_password(payload.new_password)

    locked_user = await user_base_repository.get_by_id(
        db_session, user_id=user_id, lock_row=True
    )
    if locked_user is None:
        raise user_exceptions.UserNotFoundError()

    if locked_user.password_hash != verified_password_hash:
        logger.warning(
            "password_change_denied",
            user_id=user_id,
            denial_reason="password_changed_concurrently",
            method="self_service",
        )

        raise auth_exceptions.IncorrectCurrentPasswordError()

    locked_user.password_hash = new_password_hash

    await auth_session_repository.increment_access_token_version(db_session, user_id)
    await auth_password_reset_repository.delete_by_user_id(db_session, user_id)

    user_email = locked_user.email

    await db_session.commit()

    send_email_in_background(
        send_password_changed_notification(to_email=user_email),
        email_type=EmailType.PASSWORD_CHANGED_NOTIFICATION,
    )

    logger.info(
        "password_changed",
        user_id=user_id,
        method="self_service",
    )
