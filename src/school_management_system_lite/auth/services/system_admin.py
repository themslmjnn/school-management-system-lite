from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as password_reset_repository,
)
from school_management_system_lite.auth.utils import exceptions as auth_exceptions
from school_management_system_lite.core.config import Settings
from school_management_system_lite.core.email.templates.account_activation import (
    build_account_activation_email,
)
from school_management_system_lite.core.email.templates.admin_password_reset import (
    build_admin_password_reset_email,
)
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.repositories import (
    user as user_repository,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.constants import SYSTEM_ADMIN_ROLE
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


async def create_password_reset_request(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    settings: Settings,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=SYSTEM_ADMIN_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "password_reset_request_denied",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="cannot_create_password_reset_request_for_pending_activation_accounts",
        )

        raise user_exceptions.AccountPendingActivationError(
            detail="Can not create password reset request for pending activation accounts"
        )

    raw_password_reset_token, password_reset_token_hash = generate_token()
    password_reset_token_expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES
    )

    await password_reset_repository.insert_or_upsert_password_reset_row(
        db_session=db_session,
        user_id=target_user_id,
        password_reset_token_hash=password_reset_token_hash,
        password_reset_token_expires_at=password_reset_token_expires_at,
    )

    subject, html_body = build_admin_password_reset_email(
        raw_password_reset_token, settings
    )

    db_session.add(
        Email(
            recipient_email=user.email,
            subject=subject,
            html_body=html_body,
            email_type=EmailType.ADMIN_PASSWORD_RESET,
            triggered_by=actor_id,
        )
    )

    await db_session.commit()

    logger.info(
        "password_reset_requested",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )


async def resend_activation_email(
    db_session: AsyncSession,
    *,
    actor_id: int,
    target_user_id: int,
    settings: Settings,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=SYSTEM_ADMIN_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status != UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "resend_activation_email_denied",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="cannot_resend_activation_email_to_non_pending_activation_accounts",
        )

        raise auth_exceptions.AccountNotPendingActivationError(
            detail="Can not resend activation email to non-pending activation accounts"
        )

    raw_activation_token, activation_token_hash = generate_token()
    activation_token_expires_at = datetime.now(UTC) + timedelta(
        hours=settings.ACTIVATION_TOKEN_EXPIRES_HOURS
    )

    await activation_repository.insert_or_upsert_activation_row(
        db_session=db_session,
        user_id=target_user_id,
        activation_token_hash=activation_token_hash,
        activation_token_expires_at=activation_token_expires_at,
    )

    subject, html_body = build_account_activation_email(
        user.email, raw_activation_token, settings
    )

    db_session.add(
        Email(
            recipient_email=user.email,
            subject=subject,
            html_body=html_body,
            email_type=EmailType.ACCOUNT_ACTIVATION,
            triggered_by=actor_id,
        )
    )

    await db_session.commit()

    logger.info(
        "activation_email_resent",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )
