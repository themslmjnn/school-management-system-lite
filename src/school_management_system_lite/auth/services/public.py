from datetime import UTC, datetime

import structlog
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas.public import (
    ActivateAccount,
    LoginResponse,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils import tokens as auth_tokens
from school_management_system_lite.auth.utils.helpers import (
    normalize_email,
    normalize_user_agent,
)
from school_management_system_lite.auth.utils.security import (
    hash_password,
    sha256,
    verify_password,
)
from school_management_system_lite.core.config import Settings
from school_management_system_lite.core.email.service import send_email_in_background
from school_management_system_lite.core.email.templates.account_activated_email import (
    send_account_activated_email,
)
from school_management_system_lite.emails.enums import EmailType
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
    settings: Settings,
) -> LoginResponse:
    user = await user_base_repository.get_by_email(
        db_session, email=normalize_email(form_data.username)
    )
    if user is None:
        await verify_password(plain_password=form_data.password, hashed_password=None)

        logger.warning(
            "login_failed",
            failure_reason="user_not_found",
        )

        raise auth_exceptions.InvalidCredentialsError()

    user_id = user.id

    if not await verify_password(form_data.password, user.password_hash):
        logger.warning(
            "login_failed",
            failure_reason="incorrect_password"
            if user.password_hash is not None
            else "user_password_is_not_set",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "login_failed",
            failure_reason="account_not_activated",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    if user.status == UserStatus.INACTIVE:
        logger.warning(
            "login_failed",
            failure_reason="account_inactive",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    user_session = await auth_session_repository.get_by_user_id(db_session, user_id)
    if user_session is None:
        user_session = UserSession(user_id=user_id)

        db_session.add(user_session)
        await db_session.flush()
    else:
        user_session.access_token_version += 1

    user_session.ip_address = ip_address
    user_session.user_agent = normalize_user_agent(user_agent)

    access_token = auth_tokens.create_access_token(
        user_id=user_id,
        role=user.role,
        session_id=user_session.id,
        access_token_version=user_session.access_token_version,
        settings=settings,
    )

    await db_session.commit()

    logger.info(
        "user_logged_in",
        user_id=user_id,
        role=user.role,
        session_id=user_session.id,
    )

    return LoginResponse(access_token=access_token, token_type="bearer")


async def activate_account(
    db_session: AsyncSession,
    payload: ActivateAccount,
) -> None:
    activation_token_hash = sha256(payload.activation_token)

    user = await auth_activation_repository.get_by_activation_token_hash(
        db_session, activation_token_hash
    )
    if user is None or user.activation is None:
        logger.warning(
            "activation_failed",
            failure_reason="activation_token_not_found",
        )

        raise auth_exceptions.InvalidActivationTokenError()

    if datetime.now(UTC) > user.activation.activation_token_expires_at:
        logger.warning(
            "activation_failed",
            user_id=user.id,
            failure_reason="activation_token_expired",
        )

        raise auth_exceptions.ExpiredActivationTokenError()

    if user.status != UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "activation_failed",
            user_id=user.id,
            status=user.status,
            failure_reason="wrong_user_status",
        )

        raise auth_exceptions.UserNotPendingActivationError()

    claimed = await auth_session_repository.claim_activation_token(db_session, user.id)

    if not claimed:
        logger.warning(
            "activation_failed",
            user_id=user.id,
            failure_reason="concurrent_claim",
        )

        raise auth_exceptions.InvalidActivationTokenError()

    user.password_hash = await hash_password(payload.new_password)
    user.status = UserStatus.ACTIVE

    await db_session.commit()

    send_email_in_background(
        send_account_activated_email(to_email=user.email),
        email_type=EmailType.ACCOUNT_ACTIVATED,
    )

    logger.info(
        "account_activated",
        user_id=user.id,
        role=user.role,
    )
