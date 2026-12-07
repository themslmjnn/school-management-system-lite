from datetime import UTC, datetime, timedelta

import structlog
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.activation import UserActivation
from school_management_system_lite.auth.repositories import (
    session as auth_session_repository,
)
from school_management_system_lite.core.config import Settings
from school_management_system_lite.core.email.service import send_email_in_background
from school_management_system_lite.core.email.templates.account_activation import (
    build_account_activation_email,
)
from school_management_system_lite.core.email.templates.admin_account_activation import (
    send_admin_account_reactivation_email,
)
from school_management_system_lite.core.email.templates.admin_account_deactivation import (
    build_admin_account_deactivation_email,
)
from school_management_system_lite.core.email.templates.admin_user_email_override import (
    build_admin_email_override_email,
)
from school_management_system_lite.core.email.templates.admin_user_identity_override import (
    send_admin_identity_override_email,
)
from school_management_system_lite.core.enums import OrderBy
from school_management_system_lite.core.pagination import PaginatedResponse
from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.core.redis.wrappers import (
    delete_cache,
    get_cache,
    set_cache,
)
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.emails.enums import EmailType
from school_management_system_lite.emails.models import Email
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    base as user_base_repository,
)
from school_management_system_lite.users.schemas import (
    system_admin as user_admin_schemas,
)
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.constants import (
    STAFF_ROLES,
    STUDENT_ROLE,
    SYSTEM_ADMIN_ROLE,
)
from school_management_system_lite.users.utils.enums import UserSortField, UserStatus
from school_management_system_lite.users.utils.helpers import (
    get_integrity_error_constraint_name,
)

logger = structlog.get_logger(__name__)


async def create_user(
    db_session: AsyncSession,
    actor_id: int,
    payload: user_admin_schemas.CreateUserAdmin,
    settings: Settings,
) -> User:
    try:
        user = User(
            first_name=payload.first_name,
            last_name=payload.last_name,
            middle_name=payload.middle_name,
            date_of_birth=payload.date_of_birth,
            address=payload.address,
            phone_number=payload.phone_number,
            email=payload.email,
            role=payload.role,
            status=UserStatus.PENDING_ACTIVATION,
            created_by=actor_id,
        )

        db_session.add(user)
        await db_session.flush()

        raw_activation_token, activation_token_hash = generate_token()
        activation_token_expires_at = datetime.now(UTC) + timedelta(
            hours=settings.ACTIVATION_TOKEN_EXPIRES_HOURS
        )

        db_session.add(
            UserActivation(
                user_id=user.id,
                activation_token_hash=activation_token_hash,
                activation_token_expires_at=activation_token_expires_at,
            )
        )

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
        await db_session.refresh(user)

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "user_registration_failed",
            failure_reason="integrity_error",
            constraint_name=constraint_name,
            requested_by=actor_id,
        )

        user_exceptions.handle_phone_number_integrity_error(constraint_name)
        user_exceptions.handle_email_integrity_error(constraint_name)

        raise

    logger.info(
        "user_registered",
        user_id=user.id,
        created_by=actor_id,
    )

    return user


async def list_staff(
    db_session: AsyncSession,
    skip: int,
    limit: int,
    filters: user_admin_schemas.UserFiltersAdmin,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse:
    staff, total = await user_base_repository.list_users(
        db_session,
        allowed_roles=STAFF_ROLES,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=staff,
        total=total,
        skip=skip,
        limit=limit,
        has_more=skip + limit < total,
    )


async def get_staff(
    db_session: AsyncSession, redis_client: Redis | None, user_id: int
) -> user_admin_schemas.UserResponseAdminDetailed:
    cache_key = UsersCacheKeys.detailed_response_key_admin(user_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return user_admin_schemas.UserResponseAdminDetailed.model_validate(cached_value)

    staff = await user_base_repository.get_by_id(
        db_session, user_id, allowed_roles=STAFF_ROLES
    )
    if staff is None:
        raise user_exceptions.UserNotFoundError()

    response = user_admin_schemas.UserResponseAdminDetailed.model_validate(staff)

    await set_cache(redis_client, cache_key, response.model_dump(mode="json"), ttl=900)

    return response


async def list_students(
    db_session: AsyncSession,
    skip: int,
    limit: int,
    filters: user_admin_schemas.UserFiltersAdmin,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse:
    students, total = await user_base_repository.list_users(
        db_session,
        allowed_roles=STUDENT_ROLE,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=students,
        total=total,
        skip=skip,
        limit=limit,
        has_more=skip + limit < total,
    )


async def get_student(
    db_session: AsyncSession, redis_client: Redis | None, user_id: int
) -> user_admin_schemas.UserResponseAdminDetailed:
    cache_key = UsersCacheKeys.detailed_response_key_admin(user_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return user_admin_schemas.UserResponseAdminDetailed.model_validate(cached_value)

    student = await user_base_repository.get_by_id(
        db_session, user_id, allowed_roles=STUDENT_ROLE
    )
    if student is None:
        raise user_exceptions.UserNotFoundError()

    response = user_admin_schemas.UserResponseAdminDetailed.model_validate(student)

    await set_cache(redis_client, cache_key, response.model_dump(mode="json"), ttl=900)

    return response


async def update_user_identity(
    db_session: AsyncSession,
    redis_client: Redis | None,
    resend_client: AsyncClient | None,
    actor_id: int,
    user_id: int,
    payload: user_admin_schemas.UpdateUserIdentityAdmin,
) -> None:
    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if not payload.model_dump(exclude_unset=True):
        return

    try:
        is_new_value = False

        for field, value in payload.model_dump(exclude_unset=True).items():
            if getattr(user, field) != value:
                setattr(user, field, value)

                is_new_value = True

        if not is_new_value:
            return

        user_email = user.email

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "updating_user_identity_failed",
            failure_reason="integrity_error",
            constraint_name=constraint_name,
            user_id=user_id,
            requested_by=actor_id,
        )

        user_exceptions.handle_phone_number_integrity_error(constraint_name)

        raise

    await delete_cache(
        redis_client,
        UsersCacheKeys.detailed_staff_response_key_admin(user_id),
        UsersCacheKeys.detailed_student_response_key_admin(user_id),
        UsersCacheKeys.detailed_response_key_staff(user_id),
        UsersCacheKeys.detailed_response_key_self(user_id),
    )

    send_email_in_background(
        send_admin_identity_override_email(resend_client, user_email),
        email_type=EmailType.ADMIN_USER_IDENTITY_OVERRIDE,
    )

    logger.info(
        "user_identity_updated",
        user_id=user_id,
        actor_id=actor_id,
        method="admin_update",
    )


async def update_user_email(
    db_session: AsyncSession,
    redis_client: Redis | None,
    actor_id: int,
    user_id: int,
    payload: user_admin_schemas.UpdateUserEmailAdmin,
) -> None:
    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    try:
        if user.email == payload.email:
            return

        old_email = user.email

        user.email = payload.email

        user_session = await auth_session_repository.get_by_user_id(db_session, user_id)
        if user_session is not None:
            user_session.access_token_version += 1
            user_session.refresh_token_hash = None
            user_session.refresh_token_expires_at = None

        subject, html_body = build_admin_email_override_email(
            user.email,
        )

        db_session.add(
            Email(
                recipient_email=payload.email,
                subject=subject,
                html_body=html_body,
                email_type=EmailType.ADMIN_USER_EMAIL_OVERRIDE,
                triggered_by=actor_id,
            )
        )
        db_session.add(
            Email(
                recipient_email=old_email,
                subject=subject,
                html_body=html_body,
                email_type=EmailType.ADMIN_USER_EMAIL_OVERRIDE,
                triggered_by=actor_id,
            )
        )

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "updating_user_email_failed",
            failure_reason="integrity_error",
            constraint_name=constraint_name,
            user_id=user_id,
            requested_by=actor_id,
        )

        user_exceptions.handle_email_integrity_error(constraint_name)

        raise

    await delete_cache(
        redis_client,
        UsersCacheKeys.detailed_staff_response_key_admin(user_id),
        UsersCacheKeys.detailed_student_response_key_admin(user_id),
        UsersCacheKeys.detailed_response_key_self(user_id),
    )

    logger.info(
        "user_email_updated",
        user_id=user_id,
        actor_id=actor_id,
        method="admin_update",
    )


async def deactivate_user_account(
    db_session: AsyncSession, redis_client: Redis | None, actor_id: int, user_id: int
) -> None:
    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "user_account_deactivation_failed",
            failure_reason="account_status_is_pending_activation",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserPendingActivationError()

    if user.status == UserStatus.INACTIVE:
        logger.warning(
            "user_account_deactivation_failed",
            failure_reason="user_account_is_already_inactive",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserAlreadyInactiveError()

    user.status = UserStatus.INACTIVE

    user_session = await auth_session_repository.get_by_user_id(db_session, user.id)
    if user_session is not None:
        user_session.access_token_version += 1
        user_session.refresh_token_hash = None
        user_session.refresh_token_expires_at = None

    subject, html_body = build_admin_account_deactivation_email()

    db_session.add(
        Email(
            recipient_email=user.email,
            subject=subject,
            html_body=html_body,
            email_type=EmailType.ADMIN_ACCOUNT_DEACTIVATION,
            triggered_by=actor_id,
        )
    )

    await db_session.commit()

    await delete_cache(
        redis_client,
        UsersCacheKeys.detailed_staff_response_key_admin(user_id),
        UsersCacheKeys.detailed_student_response_key_admin(user_id),
        UsersCacheKeys.detailed_response_key_staff(user_id),
    )

    logger.info(
        "user_account_deactivated",
        user_id=user_id,
        actor_id=actor_id,
    )


async def reactivate_user_account(
    db_session: AsyncSession,
    redis_client: Redis | None,
    resend_client: AsyncClient | None,
    actor_id: int,
    user_id: int,
) -> None:
    user = await user_base_repository.get_by_id(
        db_session, user_id, excluded_roles=SYSTEM_ADMIN_ROLE
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "user_account_reactivation_failed",
            failure_reason="account_status_is_pending_activation",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserPendingActivationError()

    if user.status == UserStatus.GRADUATED:
        logger.warning(
            "user_account_reactivation_failed",
            failure_reason="account_status_is_graduated",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserGraduatedError()

    if user.status == UserStatus.ACTIVE:
        logger.warning(
            "user_account_reactivation_failed",
            failure_reason="user_is_already_active",
            user_id=user_id,
            requested_by=actor_id,
        )

        raise user_exceptions.UserAlreadyActiveError()

    user.status = UserStatus.ACTIVE

    await db_session.commit()

    await delete_cache(
        redis_client,
        UsersCacheKeys.detailed_staff_response_key_admin(user_id),
        UsersCacheKeys.detailed_student_response_key_admin(user_id),
        UsersCacheKeys.detailed_response_key_staff(user_id),
    )

    send_email_in_background(
        send_admin_account_reactivation_email(resend_client, user.email),
        email_type=EmailType.ADMIN_ACCOUNT_REACTIVATION,
    )

    logger.info(
        "user_account_reactivated",
        user_id=user_id,
        actor_id=actor_id,
    )
