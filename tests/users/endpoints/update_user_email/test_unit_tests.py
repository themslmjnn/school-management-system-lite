import itertools
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock

import pytest
from redis.asyncio import Redis
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.password_reset import (
    UserPasswordReset,
)
from school_management_system_lite.auth.repositories import (
    activation as activation_repository,
)
from school_management_system_lite.auth.repositories import (
    password_reset as password_reset_repository,
)
from school_management_system_lite.auth.repositories import (
    session as session_repository,
)
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    email_change as email_change_repository,
)
from school_management_system_lite.users.schemas import system_admin as user_schemas
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_email_change, make_user

NEW_EMAIL = "updated_email@gmail.com"
OVERRIDE_EMAIL_SUBJECT = "Your email address has been updated"

UNKNOWN_USER_ID = 999999

TARGETABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

EXISTING_AND_TARGET_ROLE_PAIRS = [
    pytest.param(
        existing_role,
        target_role,
        id=f"{existing_role.name.lower()}_exists-{target_role.name.lower()}_updated",
    )
    for existing_role, target_role in itertools.product(TARGETABLE_ROLES, repeat=2)
]

UpdateEmail = Callable[..., Awaitable[None]]


def _unchanged_fields(user: User) -> dict[str, Any]:
    return {
        "first_name": user.first_name,
        "last_name": user.last_name,
        "middle_name": user.middle_name,
        "date_of_birth": user.date_of_birth,
        "address": user.address,
        "phone_number": user.phone_number,
        "password_hash": user.password_hash,
        "role": user.role,
        "status": user.status,
        "created_by": user.created_by,
    }


async def _make_user_with_pending_rows(test_db_session: AsyncSession) -> User:
    user = await make_user(
        test_db_session,
        role=UserRole.TEACHER,
        status=UserStatus.PENDING_ACTIVATION,
    )
    await make_email_change(test_db_session, user)

    _, password_reset_token_hash = generate_token()
    test_db_session.add(
        UserPasswordReset(
            user_id=user.id,
            password_reset_token_hash=password_reset_token_hash,
            password_reset_token_expires_at=datetime.now(UTC) + timedelta(minutes=15),
        )
    )
    await test_db_session.flush()

    return user


async def _get_pending_rows(
    test_db_session: AsyncSession, user_id: int
) -> tuple[object, ...]:
    return (
        await email_change_repository.get_by_user_id(test_db_session, user_id),
        await activation_repository.get_by_user_id(test_db_session, user_id),
        await password_reset_repository.get_by_user_id(test_db_session, user_id),
    )


@pytest.fixture
def update_email(test_db_session: AsyncSession, system_admin: User) -> UpdateEmail:
    system_admin_id = system_admin.id

    async def _update_email(
        user_id: int,
        new_email: str = NEW_EMAIL,
        *,
        actor_id: int = system_admin_id,
        redis_client: Redis | None = None,
    ) -> None:
        await user_service.update_user_email(
            test_db_session,
            redis_client,
            actor_id=actor_id,
            target_user_id=user_id,
            payload=user_schemas.UpdateUserEmailAdmin(email=new_email),
        )

    return _update_email


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "target_role",
        TARGETABLE_ROLES,
        ids=[role.name.lower() for role in TARGETABLE_ROLES],
    )
    async def test_update_user_email_for_non_admin_user_saves_new_email(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
        target_role: UserRole,
    ) -> None:
        target_user = await make_user(test_db_session, role=target_role)

        fields_before_update = _unchanged_fields(target_user)

        await update_email(target_user.id)

        await test_db_session.refresh(target_user)

        assert target_user.email == NEW_EMAIL
        assert _unchanged_fields(target_user) == fields_before_update

    @pytest.mark.parametrize(
        "user_status",
        list(UserStatus),
        ids=[user_status.name.lower() for user_status in UserStatus],
    )
    async def test_update_user_email_for_user_of_any_status_saves_new_email(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
        user_status: UserStatus,
    ) -> None:
        target_user = await make_user(test_db_session, status=user_status)

        await update_email(target_user.id)

        await test_db_session.refresh(target_user)

        assert target_user.email == NEW_EMAIL

    async def test_update_user_email_for_user_without_session_saves_new_email(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        user_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert user_session is not None

        await test_db_session.delete(user_session)
        await test_db_session.commit()

        await update_email(target_user.id)

        await test_db_session.refresh(target_user)

        assert target_user.email == NEW_EMAIL

    async def test_update_user_email_with_current_email_changes_nothing(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
        mock_users_delete_cache_admin: AsyncMock,
    ) -> None:
        target_user = await _make_user_with_pending_rows(test_db_session)

        user_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert user_session is not None

        original_email = target_user.email
        original_token_version = user_session.access_token_version

        await update_email(target_user.id, original_email)

        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session, original_email, order_by=OrderBy.DESC
        )
        pending_rows = await _get_pending_rows(test_db_session, target_user.id)

        await test_db_session.refresh(target_user)
        await test_db_session.refresh(user_session)

        assert target_user.email == original_email
        assert user_session.access_token_version == original_token_version
        assert len(queued_emails) == 0
        assert all(pending_rows)

        mock_users_delete_cache_admin.assert_not_awaited()


class TestEmailRowCreation:
    async def test_update_user_email_queues_override_email_to_old_address_only(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        old_email = target_user.email

        await update_email(target_user.id)

        old_address_emails = await email_repository.get_by_recipient_email(
            test_db_session, old_email, order_by=OrderBy.DESC
        )
        new_address_emails = await email_repository.get_by_recipient_email(
            test_db_session, NEW_EMAIL, order_by=OrderBy.DESC
        )

        assert len(old_address_emails) == 1
        assert len(new_address_emails) == 0

        queued_email = old_address_emails[0]

        assert queued_email.recipient_email == old_email
        assert queued_email.subject == OVERRIDE_EMAIL_SUBJECT
        assert queued_email.email_type == EmailType.ADMIN_USER_EMAIL_OVERRIDE
        assert queued_email.status == EmailStatus.PENDING
        assert queued_email.triggered_by == system_admin.id
        assert NEW_EMAIL in queued_email.html_body


class TestPendingRowsDeletion:
    async def test_update_user_email_for_user_with_pending_rows_deletes_them(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await _make_user_with_pending_rows(test_db_session)

        await update_email(target_user.id)

        pending_rows = await _get_pending_rows(test_db_session, target_user.id)

        assert pending_rows == (None, None, None)

    async def test_update_user_email_for_target_user_keeps_other_users_pending_rows(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await _make_user_with_pending_rows(test_db_session)
        other_user = await _make_user_with_pending_rows(test_db_session)

        await update_email(target_user.id)

        other_pending_rows = await _get_pending_rows(test_db_session, other_user.id)

        assert all(other_pending_rows)


class TestSessionInvalidation:
    async def test_update_user_email_for_user_with_session_invalidates_access_token(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        user_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert user_session is not None

        original_token_version = user_session.access_token_version

        await update_email(target_user.id)

        await test_db_session.refresh(user_session)

        assert user_session.access_token_version == original_token_version + 1

    async def test_update_user_email_for_target_user_leaves_other_users_access_token_version_unchanged(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        other_user = await make_user(test_db_session, role=UserRole.TEACHER)
        other_session = await session_repository.get_by_user_id(
            test_db_session, other_user.id
        )

        assert other_session is not None

        original_other_token_version = other_session.access_token_version

        await update_email(target_user.id)

        await test_db_session.refresh(other_session)

        assert other_session.access_token_version == original_other_token_version


class TestCacheHandling:
    async def test_update_user_email_with_redis_client_deletes_user_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        update_email: UpdateEmail,
        mock_users_delete_cache_admin: AsyncMock,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)

        await update_email(target_user.id, redis_client=test_redis_client)

        mock_users_delete_cache_admin.assert_awaited_once()

        awaited_call = mock_users_delete_cache_admin.await_args

        assert awaited_call is not None
        assert awaited_call.args[0] is test_redis_client
        assert set(awaited_call.args[1:]) == {
            UserCacheKeys.student_detailed_response_key_admin(target_user.id),
            UserCacheKeys.staff_detailed_response_key_admin(target_user.id),
            UserCacheKeys.detailed_response_key_self(target_user.id),
        }


class TestDBConstraintsHandling:
    @pytest.mark.parametrize(
        ["existing_role", "target_role"], EXISTING_AND_TARGET_ROLE_PAIRS
    )
    async def test_update_user_email_with_taken_email_raises_email_taken_error(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
        mock_users_delete_cache_admin: AsyncMock,
        existing_role: UserRole,
        target_role: UserRole,
    ) -> None:
        existing_user = await make_user(test_db_session, role=existing_role)
        target_user = await make_user(test_db_session, role=target_role)
        user_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert user_session is not None

        await test_db_session.commit()

        taken_email = existing_user.email
        original_email = target_user.email
        original_token_version = user_session.access_token_version

        with pytest.raises(user_exceptions.EmailAlreadyTakenError):
            await update_email(target_user.id, taken_email)

        await test_db_session.refresh(target_user)
        await test_db_session.refresh(user_session)

        assert target_user.email == original_email
        assert user_session.access_token_version == original_token_version

        for recipient_email in (original_email, taken_email):
            queued_emails = await email_repository.get_by_recipient_email(
                test_db_session, recipient_email, order_by=OrderBy.DESC
            )

            assert len(queued_emails) == 0

        mock_users_delete_cache_admin.assert_not_awaited()


class TestUnexpectedFailureHandling:
    async def test_update_user_email_with_unknown_actor_reraises_integrity_error(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
        mock_users_delete_cache_admin: AsyncMock,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        user_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert user_session is not None

        await test_db_session.commit()

        original_email = target_user.email
        original_token_version = user_session.access_token_version

        with pytest.raises(IntegrityError, match="fk_emails_triggered_by_users"):
            await update_email(target_user.id, actor_id=UNKNOWN_USER_ID)

        await test_db_session.refresh(target_user)
        await test_db_session.refresh(user_session)

        assert target_user.email == original_email
        assert user_session.access_token_version == original_token_version

        mock_users_delete_cache_admin.assert_not_awaited()

    async def test_update_user_email_with_failed_commit_keeps_pending_rows(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        target_user = await _make_user_with_pending_rows(test_db_session)
        target_user_id = target_user.id

        await test_db_session.commit()

        with pytest.raises(IntegrityError, match="fk_emails_triggered_by_users"):
            await update_email(target_user_id, actor_id=UNKNOWN_USER_ID)

        pending_rows = await _get_pending_rows(test_db_session, target_user_id)

        assert all(pending_rows)


class TestUpdatableUsers:
    async def test_update_user_email_for_system_admin_raises_user_not_found_error(
        self,
        test_db_session: AsyncSession,
        update_email: UpdateEmail,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)

        with pytest.raises(user_exceptions.UserNotFoundError):
            await update_email(other_admin.id)

    async def test_update_user_email_for_unknown_user_raises_user_not_found_error(
        self,
        update_email: UpdateEmail,
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await update_email(UNKNOWN_USER_ID)
