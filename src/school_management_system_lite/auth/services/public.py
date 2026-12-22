from datetime import UTC, datetime, timedelta

import structlog
from fastapi.security import OAuth2PasswordRequestForm
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.auth.schemas.public import (
    ActivateAccount,
    ForgotPassword,
    LoginResponse,
    ResetPassword,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.auth.utils import tokens as auth_tokens
from school_management_system_lite.auth.utils.helpers import (
    normalize_email,
    normalize_user_agent,
)
from school_management_system_lite.auth.utils.security import (
    hash_password,
    verify_password,
)
from school_management_system_lite.core.config import Settings
from school_management_system_lite.core.email.service import send_email_in_background
from school_management_system_lite.core.email.templates.account_activated_email import (
    send_account_activated_email,
)
from school_management_system_lite.core.email.templates.forgot_password_email import (
    build_forgot_password_email,
)
from school_management_system_lite.core.email.templates.password_changed_notification import (
    send_password_changed_notification,
)
from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.core.redis.wrappers import delete_cache
from school_management_system_lite.core.security import generate_token, sha256
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


from pydantic_core import PydanticCustomError

from school_management_system_lite.users.utils.validators import validate_email


async def login(
    db_session: AsyncSession,
    form_data: OAuth2PasswordRequestForm,
    ip_address: str | None,
    user_agent: str | None,
    settings: Settings,
) -> LoginResponse:
    try:
        email: str | None = validate_email(form_data.username)

    except PydanticCustomError:
        email = None

    user = (
        await user_base_repository.get_by_email(db_session, email=email)
        if email is not None
        else None
    )

    if user is None:
        await verify_password(plain_password=form_data.password, hashed_password=None)

        logger.warning(
            "login_failed",
            failure_reason="user_not_found"
            if email is not None
            else "invalid_email_format",
        )

        raise auth_exceptions.InvalidCredentialsError()

    user_id = user.id
    verified_password_hash = user.password_hash

    if not await verify_password(form_data.password, verified_password_hash):
        logger.warning(
            "login_failed",
            failure_reason="incorrect_password"
            if verified_password_hash is not None
            else "user_password_is_not_set",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    user = await user_base_repository.get_by_id_for_share(db_session, user_id=user_id)

    if user is None or user.password_hash != verified_password_hash:
        logger.warning(
            "login_failed",
            failure_reason="credentials_changed_during_login",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    if user.status in (UserStatus.PENDING_ACTIVATION, UserStatus.INACTIVE):
        logger.warning(
            "login_failed",
            failure_reason=f"user_account_{user.status}",
            user_id=user_id,
        )

        raise auth_exceptions.InvalidCredentialsError()

    user_session = (
        await auth_session_repository.upsert_or_increment_access_token_version(
            db_session,
            user_id=user_id,
        )
    )

    user_session.ip_address = ip_address
    user_session.user_agent = normalize_user_agent(user_agent)

    user_role = user.role
    session_id = user_session.id

    access_token = auth_tokens.create_access_token(
        user_id=user_id,
        role=user_role,
        session_id=session_id,
        access_token_version=user_session.access_token_version,
        settings=settings,
    )

    await db_session.commit()

    logger.info(
        "user_logged_in",
        user_id=user_id,
        role=user_role,
        session_id=session_id,
    )

    return LoginResponse(access_token=access_token, token_type="bearer")


async def activate_account(
    db_session: AsyncSession,
    redis_client: Redis | None,
    payload: ActivateAccount,
) -> None:
    activation_token_hash = sha256(payload.activation_token)

    user = await auth_activation_repository.get_by_activation_token_hash(
        db_session, activation_token_hash, lock_row=True
    )
    if user is None:
        logger.warning(
            "account_activation_failed",
            failure_reason="activation_token_not_found",
        )

        raise auth_exceptions.InvalidActivationTokenError()

    user_id = user.id
    user_email = user.email

    if datetime.now(UTC) > user.activation.activation_token_expires_at:
        logger.warning(
            "account_activation_failed",
            user_id=user_id,
            failure_reason="activation_token_expired",
        )

        raise auth_exceptions.ExpiredActivationTokenError()

    if user.status != UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "account_activation_failed",
            user_id=user_id,
            status=user.status,
            failure_reason="wrong_user_status",
        )

        raise auth_exceptions.UserNotPendingActivationError()

    await db_session.delete(user.activation)

    user.password_hash = await hash_password(payload.new_password)
    user.status = UserStatus.ACTIVE

    await db_session.commit()

    await delete_cache(
        redis_client,
        UsersCacheKeys.student_detailed_response_key_admin(user_id),
        UsersCacheKeys.staff_detailed_response_key_admin(user_id),
    )

    send_email_in_background(
        send_account_activated_email(to_email=user_email),
        email_type=EmailType.ACCOUNT_ACTIVATED,
    )

    logger.info(
        "account_activated",
        user_id=user_id,
        role=user.role,
    )


async def forgot_password(
    db_session: AsyncSession, payload: ForgotPassword, settings: Settings
) -> None:
    user = await user_base_repository.get_by_email(
        db_session, email=normalize_email(payload.email), lock_key_share=True
    )
    if user is None:
        logger.warning(
            "password_reset_request_failed",
            failure_reason="user_not_found",
        )

        return

    user_id = user.id

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "password_reset_request_denied",
            user_id=user_id,
            denial_reason="cannot_create_password_reset_request_for_pending_activation_users",
        )

        return

    raw_password_reset_token, password_reset_token_hash = generate_token()
    password_reset_token_expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES
    )

    await auth_password_reset_repository.insert_or_upsert_password_reset_row(
        db_session=db_session,
        user_id=user_id,
        password_reset_token_hash=password_reset_token_hash,
        password_reset_token_expires_at=password_reset_token_expires_at,
    )

    subject, html_body = build_forgot_password_email(raw_password_reset_token, settings)

    db_session.add(
        Email(
            recipient_email=user.email,
            subject=subject,
            html_body=html_body,
            email_type=EmailType.FORGOT_PASSWORD_REQUEST,
            triggered_by=user_id,
        )
    )

    await db_session.commit()

    logger.info(
        "password_reset_requested",
        user_id=user_id,
    )


async def reset_password(db_session: AsyncSession, payload: ResetPassword) -> None:
    reset_password_token_hash = sha256(payload.reset_password_token)

    user = await auth_password_reset_repository.get_by_password_reset_token_hash(
        db_session, reset_password_token_hash, lock_row=False
    )
    if user is not None:
        await db_session.refresh(user, with_for_update=True)

        user = await auth_password_reset_repository.get_by_password_reset_token_hash(
            db_session, reset_password_token_hash, lock_row=True
        )

    if user is None:
        logger.warning(
            "reset_password_failed",
            failure_reason="reset_password_token_not_found",
        )

        raise auth_exceptions.InvalidPasswordResetTokenError()

    user_id = user.id
    user_email = user.email

    if datetime.now(UTC) > user.password_reset.password_reset_token_expires_at:
        logger.warning(
            "reset_password_failed",
            user_id=user_id,
            failure_reason="password_reset_token_expired",
        )

        raise auth_exceptions.ExpiredPasswordResetTokenError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "reset_password_failed",
            user_id=user_id,
            failure_reason=f"account_status_{user.status}",
        )

        raise auth_exceptions.InvalidPasswordResetTokenError()

    if await verify_password(payload.new_password, user.password_hash):
        logger.warning(
            "reset_password_failed",
            user_id=user_id,
            failure_reason="same_password",
        )

        raise auth_exceptions.SamePasswordError()

    user.password_hash = await hash_password(payload.new_password)

    await auth_password_reset_repository.delete_by_user_id(db_session, user_id)
    await auth_session_repository.increment_access_token_version(db_session, user_id)

    await db_session.commit()

    send_email_in_background(
        send_password_changed_notification(user_email),
        email_type=EmailType.PASSWORD_CHANGED_NOTIFICATION,
    )

    logger.info(
        "password_reset_completed",
        user_id=user_id,
    )
