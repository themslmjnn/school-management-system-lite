from datetime import UTC, datetime, timedelta
from typing import cast

import structlog
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as session_repository,
)
from school_management_system_lite.core.config import Settings
from school_management_system_lite.core.email.service import send_email_in_background
from school_management_system_lite.core.email.templates.email_change_request import (
    build_email_change_email,
)
from school_management_system_lite.core.email.templates.email_changed_notification import (
    send_email_changed_notification,
)
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.core.redis.wrappers import (
    delete_cache,
    get_cache,
    set_cache,
)
from school_management_system_lite.core.security import generate_token, sha256
from school_management_system_lite.core.utils.helpers import (
    get_integrity_error_constraint_name,
)
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.models.email_change import UserEmailChange
from school_management_system_lite.users.repositories import (
    email_change as email_change_repository,
)
from school_management_system_lite.users.repositories import (
    user as user_repository,
)
from school_management_system_lite.users.schemas import (
    authenticated as user_schemas,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


async def get_my_profile(
    db_session: AsyncSession,
    redis_client: Redis | None,
    user_id: int,
) -> user_schemas.UserSelfResponseDetailed:
    cache_key = UserCacheKeys.detailed_response_key_self(user_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return user_schemas.UserSelfResponseDetailed.model_validate(cached_value)

    user = await user_repository.get_by_id(db_session, user_id=user_id)
    if user is None:
        raise user_exceptions.UserNotFoundError()

    response = user_schemas.UserSelfResponseDetailed.model_validate(user)

    await set_cache(
        redis_client,
        key=cache_key,
        value=response.model_dump(mode="json"),
        ttl=900,
    )

    return response


async def request_email_change(
    db_session: AsyncSession,
    user_id: int,
    payload: user_schemas.RequestEmailChange,
    settings: Settings,
) -> None:
    user = await user_repository.get_by_id(db_session, user_id=user_id)
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.email == payload.new_email:
        return

    if await user_repository.get_by_email(db_session, payload.new_email) is not None:
        logger.warning(
            "email_change_request_denied",
            user_id=user_id,
            denial_reason="email_is_already_taken",
        )

        raise user_exceptions.EmailAlreadyTakenError()

    raw_email_change_token, email_change_token_hash = generate_token()
    email_change_token_expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES
    )

    await email_change_repository.insert_or_upsert_email_change_row(
        db_session=db_session,
        user_id=user.id,
        new_email=payload.new_email,
        email_change_token_hash=email_change_token_hash,
        email_change_token_expires_at=email_change_token_expires_at,
    )

    subject, html_body = build_email_change_email(
        payload.new_email, raw_email_change_token, settings
    )

    db_session.add(
        Email(
            recipient_email=payload.new_email,
            subject=subject,
            html_body=html_body,
            email_type=EmailType.EMAIL_CHANGE_REQUEST,
            triggered_by=user_id,
        )
    )

    await db_session.commit()

    logger.info(
        "email_change_requested",
        user_id=user_id,
    )


async def confirm_email_change(
    db_session: AsyncSession,
    redis_client: Redis | None,
    payload: user_schemas.ConfirmEmailChange,
) -> None:
    email_change_token_hash = sha256(payload.email_change_token)

    user = await email_change_repository.get_by_email_change_token_hash(
        db_session, email_change_token_hash, lock_row=True
    )
    if user is None:
        logger.warning(
            "email_change_confirmation_denied",
            denial_reason="email_change_token_not_found",
        )

        raise user_exceptions.InvalidEmailChangeTokenError()

    if user.status in (UserStatus.INACTIVE, UserStatus.PENDING_ACTIVATION):
        logger.warning(
            "email_change_confirmation_denied",
            denial_reason=f"account_status_is_{user.status}",
        )

        raise user_exceptions.InvalidEmailChangeTokenError()

    email_change = cast(UserEmailChange, user.email_change)
    user_id = user.id

    if email_change.email_change_token_expires_at < datetime.now(UTC):
        logger.warning(
            "email_change_confirmation_denied",
            user_id=user_id,
            denial_reason="expired_email_change_token",
        )

        raise user_exceptions.ExpiredEmailChangeTokenError()

    new_email = email_change.new_email

    try:
        old_email = user.email

        user.email = new_email

        await email_change_repository.delete_by_user_id(db_session, user_id)
        await activation_repository.delete_by_user_id(db_session, user_id)
        await password_reset_repository.delete_by_user_id(db_session, user_id)

        await session_repository.increment_access_token_version(db_session, user_id)

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.error(
            "email_change_confirmation_failed",
            user_id=user_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
            method="self_service",
        )

        user_exceptions.handle_email_integrity_error(constraint_name)

        raise

    await delete_cache(
        redis_client,
        UserCacheKeys.student_detailed_response_key_admin(user_id),
        UserCacheKeys.staff_detailed_response_key_admin(user_id),
        UserCacheKeys.detailed_response_key_self(user_id),
    )

    send_email_in_background(
        send_email_changed_notification(old_email, new_email),
        email_type=EmailType.EMAIL_CHANGED_NOTIFICATION,
    )

    logger.info(
        "email_changed",
        user_id=user_id,
        method="self_service",
    )
