from datetime import UTC, datetime, timedelta

import structlog
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.activation import UserActivation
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
from school_management_system_lite.core.email.templates.account_activation import (
    build_account_activation_email,
)
from school_management_system_lite.core.email.templates.admin_account_deactivation import (
    build_admin_account_deactivation_email,
)
from school_management_system_lite.core.email.templates.admin_account_reactivation import (
    send_admin_account_reactivation_email,
)
from school_management_system_lite.core.email.templates.admin_user_email_override import (
    build_admin_email_override_email,
)
from school_management_system_lite.core.email.templates.admin_user_identity_override import (
    send_admin_identity_override_email,
)
from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.pagination.utils import calculate_has_more
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.core.redis.wrappers import (
    delete_cache,
    get_cache,
    set_cache,
)
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.core.utils.helpers import (
    get_integrity_error_constraint_name,
)
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    email_change as email_change_repository,
)
from school_management_system_lite.users.repositories import (
    user as user_repository,
)
from school_management_system_lite.users.schemas import (
    system_admin as user_schemas,
)
from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserSortField, UserStatus

logger = structlog.get_logger(__name__)


async def create_user(
    db_session: AsyncSession,
    *,
    actor_id: int,
    payload: user_schemas.CreateUserAdmin,
    settings: Settings,
) -> User:
    try:
        new_user = User(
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

        db_session.add(new_user)
        await db_session.flush()

        new_user_id = new_user.id
        new_user_email = new_user.email

        raw_activation_token, activation_token_hash = generate_token()
        activation_token_expires_at = datetime.now(UTC) + timedelta(
            hours=settings.ACTIVATION_TOKEN_EXPIRES_HOURS
        )

        db_session.add(
            UserActivation(
                user_id=new_user_id,
                activation_token_hash=activation_token_hash,
                activation_token_expires_at=activation_token_expires_at,
            )
        )

        subject, html_body = build_account_activation_email(
            new_user_email, raw_activation_token, settings
        )

        db_session.add(
            Email(
                recipient_email=new_user_email,
                subject=subject,
                html_body=html_body,
                email_type=EmailType.ACCOUNT_ACTIVATION,
                triggered_by=actor_id,
            )
        )

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "user_creation_failed",
            actor_id=actor_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        user_exceptions.handle_phone_number_integrity_error(constraint_name)
        user_exceptions.handle_email_integrity_error(constraint_name)

        raise

    logger.info(
        "user_created",
        actor_id=actor_id,
        new_user_id=new_user_id,
    )

    return new_user


async def list_staff_members(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: user_schemas.UserFiltersAdmin,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse[User]:
    staff_members, total = await user_repository.list_users(
        db_session,
        allowed_roles=user_constants.STAFF_ROLES,
        skip=skip,
        limit=limit,
        filters=filters,
        sort_by=sort_by,
        order=order,
    )

    return PaginatedResponse(
        items=staff_members,
        total=total,
        skip=skip,
        limit=limit,
        has_more=calculate_has_more(skip, limit, total),
    )


async def get_staff_member(
    db_session: AsyncSession,
    redis_client: Redis | None,
    user_id: int,
) -> user_schemas.UserResponseAdminDetailed:
    cache_key = UserCacheKeys.staff_detailed_response_key_admin(user_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return user_schemas.UserResponseAdminDetailed.model_validate(cached_value)

    staff_member = await user_repository.get_by_id(
        db_session,
        user_id=user_id,
        allowed_roles=user_constants.STAFF_ROLES,
    )
    if staff_member is None:
        raise user_exceptions.UserNotFoundError()

    response = user_schemas.UserResponseAdminDetailed.model_validate(staff_member)

    await set_cache(
        redis_client,
        key=cache_key,
        value=response.model_dump(mode="json"),
        ttl=900,
    )

    return response


async def list_students(
    db_session: AsyncSession,
    *,
    skip: int,
    limit: int,
    filters: user_schemas.UserFiltersAdmin,
    sort_by: UserSortField,
    order: OrderBy,
) -> PaginatedResponse[User]:
    students, total = await user_repository.list_users(
        db_session,
        allowed_roles=user_constants.STUDENT_ROLE,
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
        has_more=calculate_has_more(skip, limit, total),
    )


async def get_student(
    db_session: AsyncSession,
    redis_client: Redis | None,
    user_id: int,
) -> user_schemas.UserResponseAdminDetailed:
    cache_key = UserCacheKeys.student_detailed_response_key_admin(user_id)

    cached_value = await get_cache(redis_client, cache_key)
    if cached_value is not None:
        return user_schemas.UserResponseAdminDetailed.model_validate(cached_value)

    student = await user_repository.get_by_id(
        db_session,
        user_id=user_id,
        allowed_roles=user_constants.STUDENT_ROLE,
    )
    if student is None:
        raise user_exceptions.UserNotFoundError()

    response = user_schemas.UserResponseAdminDetailed.model_validate(student)

    await set_cache(
        redis_client,
        key=cache_key,
        value=response.model_dump(mode="json"),
        ttl=900,
    )

    return response


async def update_user_identity(
    db_session: AsyncSession,
    redis_client: Redis | None,
    *,
    actor_id: int,
    target_user_id: int,
    payload: user_schemas.UpdateUserIdentityAdmin,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=user_constants.SYSTEM_ADMIN_ROLE,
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
            actor_id=actor_id,
            target_user_id=target_user_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        user_exceptions.handle_phone_number_integrity_error(constraint_name)

        raise

    await delete_cache(
        redis_client,
        UserCacheKeys.student_detailed_response_key_admin(target_user_id),
        UserCacheKeys.staff_detailed_response_key_admin(target_user_id),
        UserCacheKeys.detailed_response_key_self(target_user_id),
    )

    send_email_in_background(
        send_admin_identity_override_email(user_email),
        email_type=EmailType.ADMIN_USER_IDENTITY_OVERRIDE,
    )

    logger.info(
        "user_identity_updated",
        actor_id=actor_id,
        target_user_id=target_user_id,
        method="admin_update",
    )


async def update_user_email(
    db_session: AsyncSession,
    redis_client: Redis | None,
    *,
    actor_id: int,
    target_user_id: int,
    payload: user_schemas.UpdateUserEmailAdmin,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=user_constants.SYSTEM_ADMIN_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    try:
        if user.email == payload.email:
            return

        old_email = user.email

        user.email = payload.email

        await session_repository.increment_access_token_version(
            db_session, target_user_id
        )

        subject, html_body = build_admin_email_override_email(
            user.email,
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

        await email_change_repository.delete_by_user_id(db_session, target_user_id)
        await activation_repository.delete_by_user_id(db_session, target_user_id)
        await password_reset_repository.delete_by_user_id(db_session, target_user_id)

        await db_session.commit()

    except IntegrityError as exc:
        await db_session.rollback()

        constraint_name = get_integrity_error_constraint_name(exc)

        logger.warning(
            "updating_user_email_failed",
            actor_id=actor_id,
            target_user_id=target_user_id,
            failure_reason="integrity_error",
            constraint_name=constraint_name,
        )

        user_exceptions.handle_email_integrity_error(constraint_name)

        raise

    await delete_cache(
        redis_client,
        UserCacheKeys.student_detailed_response_key_admin(target_user_id),
        UserCacheKeys.staff_detailed_response_key_admin(target_user_id),
        UserCacheKeys.detailed_response_key_self(target_user_id),
    )

    logger.info(
        "user_email_updated",
        actor_id=actor_id,
        target_user_id=target_user_id,
        method="admin_update",
    )


async def deactivate_user_account(
    db_session: AsyncSession,
    redis_client: Redis | None,
    *,
    actor_id: int,
    target_user_id: int,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=user_constants.SYSTEM_ADMIN_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "account_deactivation_denied",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="account_is_pending_activation",
        )

        raise user_exceptions.AccountPendingActivationError()

    if user.status == UserStatus.INACTIVE:
        logger.warning(
            "account_deactivation_failed",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="account_is_already_inactive",
        )

        raise user_exceptions.AccountAlreadyInactiveError()

    user.status = UserStatus.INACTIVE

    await session_repository.increment_access_token_version(db_session, target_user_id)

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
        UserCacheKeys.student_detailed_response_key_admin(target_user_id),
        UserCacheKeys.staff_detailed_response_key_admin(target_user_id),
    )

    logger.info(
        "account_deactivated",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )


async def reactivate_user_account(
    db_session: AsyncSession,
    redis_client: Redis | None,
    *,
    actor_id: int,
    target_user_id: int,
    settings: Settings,
) -> None:
    user = await user_repository.get_by_id(
        db_session,
        user_id=target_user_id,
        excluded_roles=user_constants.SYSTEM_ADMIN_ROLE,
        lock_row=True,
    )
    if user is None:
        raise user_exceptions.UserNotFoundError()

    if user.status == UserStatus.PENDING_ACTIVATION:
        logger.warning(
            "account_reactivation_denied",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="account_is_pending_activation",
        )

        raise user_exceptions.AccountPendingActivationError()

    if user.status == UserStatus.ACTIVE:
        logger.warning(
            "account_reactivation_denied",
            actor_id=actor_id,
            target_user_id=target_user_id,
            denial_reason="account_is_already_active",
        )

        raise user_exceptions.AccountAlreadyActiveError()

    user.status = UserStatus.ACTIVE

    user_email = user.email

    await db_session.commit()

    await delete_cache(
        redis_client,
        UserCacheKeys.staff_detailed_response_key_admin(target_user_id),
        UserCacheKeys.student_detailed_response_key_admin(target_user_id),
    )

    send_email_in_background(
        send_admin_account_reactivation_email(user_email, settings),
        email_type=EmailType.ADMIN_ACCOUNT_REACTIVATION,
    )

    logger.info(
        "account_reactivated",
        actor_id=actor_id,
        target_user_id=target_user_id,
    )
