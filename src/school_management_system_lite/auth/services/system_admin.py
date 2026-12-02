from datetime import UTC, datetime, timedelta

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.activation import UserActivation
from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.email.templates.account_activation import (
    build_account_activation_email,
)
from school_management_system_lite.core.email.templates.admin_password_reset import (
    build_admin_password_reset_email,
)
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.emails.enums import EmailType
from school_management_system_lite.emails.models import Email
from school_management_system_lite.users.repositories import (
    base as user_base_repository,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.constants import SYSTEM_ADMIN_ROLE
from school_management_system_lite.users.utils.enums import UserStatus

logger = structlog.get_logger(__name__)


async def create_password_reset_request(
    db_session: AsyncSession,
    actor_id: int,
    user_id: int,
) -> None:
    settings = get_settings()

    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "password_reset_request_denied",
            denial_reason="cannot_create_password_reset_request_for_pending_activation_users",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserPendingActivationError(
            detail="Can not create password reset request for pending activation users"
        )

    raw_password_reset_token, password_reset_token_hash = generate_token()

    password_reset_token_expires_at = datetime.now(UTC) + timedelta(
        minutes=settings.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES
    )

    password_reset = await auth_password_reset_repository.get_by_user_id(
        db_session,
        user_id,
    )
    if password_reset is None:
        db_session.add(
            UserPasswordReset(
                user_id=user_id,
                password_reset_token_hash=password_reset_token_hash,
                password_reset_token_expires_at=password_reset_token_expires_at,
            )
        )
    else:
        password_reset.password_reset_token_hash = password_reset_token_hash
        password_reset.password_reset_token_expires_at = password_reset_token_expires_at

    subject, html_body = build_admin_password_reset_email(raw_password_reset_token)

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
        user_id=user_id,
        actor_id=actor_id,
    )


async def resend_activation_email(
    db_session: AsyncSession,
    actor_id: int,
    user_id: int,
) -> None:
    settings = get_settings()

    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status != UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "resend_activation_email_denied",
            denial_reason="cannot_resend_activation_email_to_non_pending_activation_user",
            user_id=user.id,
            requested_by=actor_id,
        )

        raise user_exceptions.ResendActivationEmailDenied()

    raw_activation_token, activation_token_hash = generate_token()

    activation_token_expires_at = datetime.now(UTC) + timedelta(
        hours=settings.ACTIVATION_TOKEN_EXPIRES_HOURS
    )

    activation = await auth_activation_repository.get_by_user_id(db_session, user_id)
    if activation is None:
        db_session.add(
            UserActivation(
                user_id=user.id,
                activation_token_hash=activation_token_hash,
                activation_token_expires_at=activation_token_expires_at,
            )
        )
    else:
        activation.activation_token_hash = activation_token_hash
        activation.activation_token_expires_at = activation_token_expires_at

    subject, html_body = build_account_activation_email(
        user.email, raw_activation_token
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
        "activation_email_resent_successfully",
        user_id=user_id,
        actor_id=actor_id,
    )
