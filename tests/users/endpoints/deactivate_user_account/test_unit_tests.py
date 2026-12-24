from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    session as session_repository,
)
from school_management_system_lite.core.email.templates.admin_account_deactivation import (
    build_admin_account_deactivation_email,
)
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user

UNKNOWN_USER_ID = 999999

ELIGIBLE_USERS = [
    pytest.param(UserRole.DIRECTOR, UserStatus.ACTIVE, id="active-director"),
    pytest.param(UserRole.TEACHER, UserStatus.ACTIVE, id="active-teacher"),
    pytest.param(UserRole.STUDENT, UserStatus.ACTIVE, id="active-student"),
    pytest.param(UserRole.STUDENT, UserStatus.EXPELLED, id="expelled-student"),
    pytest.param(UserRole.STUDENT, UserStatus.GRADUATED, id="graduated-student"),
    pytest.param(UserRole.STUDENT, UserStatus.WITHDRAWN, id="withdrawn-student"),
]

INELIGIBLE_STATUSES = [
    pytest.param(
        UserStatus.INACTIVE, user_exceptions.AccountAlreadyInactiveError, id="inactive"
    ),
    pytest.param(
        UserStatus.PENDING_ACTIVATION,
        user_exceptions.AccountPendingActivationError,
        id="pending_activation",
    ),
]


def _deactivation_cache_keys(user_id: int) -> tuple[str, ...]:
    return (
        UserCacheKeys.student_detailed_response_key_admin(user_id),
        UserCacheKeys.staff_detailed_response_key_admin(user_id),
    )


async def _seed_cache(redis_client: Redis, cache_keys: tuple[str, ...]) -> None:
    for cache_key in cache_keys:
        await redis_client.set(cache_key, "cached")


def _make_failing_redis_client() -> AsyncMock:
    redis_client = AsyncMock(spec=Redis)
    redis_client.delete = AsyncMock(side_effect=RedisError("Redis is down"))

    return redis_client


class TestSuccessFlow:
    @pytest.mark.parametrize(("role", "target_status"), ELIGIBLE_USERS)
    async def test_deactivate_user_account_of_eligible_user_sets_status_inactive(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        role: UserRole,
        target_status: UserStatus,
    ) -> None:
        target_user = await make_user(test_db_session, role=role, status=target_status)
        original_password_hash = target_user.password_hash

        await user_service.deactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
        )

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.INACTIVE
        assert target_user.role == role
        assert target_user.password_hash == original_password_hash

    async def test_deactivate_user_account_of_user_without_session_sets_status_inactive(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        teacher: User,
    ) -> None:
        target_session = await session_repository.get_by_user_id(
            test_db_session, teacher.id
        )
        await test_db_session.delete(target_session)
        await test_db_session.flush()

        await user_service.deactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        await test_db_session.refresh(teacher)

        assert teacher.status == UserStatus.INACTIVE


class TestEmailRowCreation:
    async def test_deactivate_user_account_of_active_user_queues_deactivation_email(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        teacher: User,
    ) -> None:
        expected_subject, expected_html_body = build_admin_account_deactivation_email()

        await user_service.deactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session,
            teacher.email,
            order_by=OrderBy.DESC,
        )

        assert len(queued_emails) == 1

        queued_email = queued_emails[0]

        assert queued_email.recipient_email == teacher.email
        assert queued_email.subject == expected_subject
        assert queued_email.html_body == expected_html_body
        assert queued_email.email_type == EmailType.ADMIN_ACCOUNT_DEACTIVATION
        assert queued_email.status == EmailStatus.PENDING
        assert queued_email.triggered_by == system_admin.id


class TestSessionInvalidation:
    async def test_deactivate_user_account_of_active_user_increments_token_version(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        teacher: User,
    ) -> None:
        target_session = await session_repository.get_by_user_id(
            test_db_session, teacher.id
        )

        assert target_session is not None
        token_version_before = target_session.access_token_version

        await user_service.deactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        await test_db_session.refresh(target_session)

        assert target_session is not None
        assert target_session.access_token_version == token_version_before + 1

    async def test_deactivate_user_account_of_active_user_keeps_other_users_token_version(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        teacher: User,
        student: User,
    ) -> None:
        other_session = await session_repository.get_by_user_id(
            test_db_session, student.id
        )

        assert other_session is not None
        token_version_before = other_session.access_token_version

        await user_service.deactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        await test_db_session.refresh(other_session)

        assert other_session is not None
        assert other_session.access_token_version == token_version_before


class TestCacheHandling:
    async def test_deactivate_user_account_of_active_user_deletes_admin_detail_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        system_admin: User,
        teacher: User,
    ) -> None:
        cache_keys = _deactivation_cache_keys(teacher.id)

        await _seed_cache(test_redis_client, cache_keys)

        await user_service.deactivate_user_account(
            test_db_session,
            test_redis_client,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        assert await test_redis_client.exists(*cache_keys) == 0

    async def test_deactivate_user_account_of_active_user_keeps_self_and_other_user_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        system_admin: User,
        teacher: User,
        student: User,
    ) -> None:
        kept_cache_keys = (
            UserCacheKeys.detailed_response_key_self(teacher.id),
            UserCacheKeys.detailed_response_key_self(student.id),
            *_deactivation_cache_keys(student.id),
        )

        await _seed_cache(test_redis_client, kept_cache_keys)

        await user_service.deactivate_user_account(
            test_db_session,
            test_redis_client,
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        assert await test_redis_client.exists(*kept_cache_keys) == len(kept_cache_keys)

    @pytest.mark.parametrize(
        ("target_status", "expected_exception"), INELIGIBLE_STATUSES
    )
    async def test_deactivate_user_account_of_ineligible_user_keeps_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        system_admin: User,
        target_status: UserStatus,
        expected_exception: type[Exception],
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)

        cache_keys = _deactivation_cache_keys(target_user.id)

        await _seed_cache(test_redis_client, cache_keys)

        with pytest.raises(expected_exception):
            await user_service.deactivate_user_account(
                test_db_session,
                test_redis_client,
                actor_id=system_admin.id,
                target_user_id=target_user.id,
            )

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)


class TestUnexpectedFailureHandling:
    async def test_deactivate_user_account_with_failed_commit_keeps_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        system_admin: User,
        teacher: User,
        mocker: MockerFixture,
    ) -> None:
        cache_keys = _deactivation_cache_keys(teacher.id)

        await _seed_cache(test_redis_client, cache_keys)

        mocker.patch.object(
            test_db_session,
            "commit",
            side_effect=SQLAlchemyError("Commit failed"),
        )

        with pytest.raises(SQLAlchemyError):
            await user_service.deactivate_user_account(
                test_db_session,
                test_redis_client,
                actor_id=system_admin.id,
                target_user_id=teacher.id,
            )

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)

    async def test_deactivate_user_account_with_failing_redis_persists_status(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        teacher: User,
    ) -> None:
        await user_service.deactivate_user_account(
            test_db_session,
            _make_failing_redis_client(),
            actor_id=system_admin.id,
            target_user_id=teacher.id,
        )

        await test_db_session.refresh(teacher)

        assert teacher.status == UserStatus.INACTIVE


class TestUpdatableRoles:
    async def test_deactivate_user_account_of_own_admin_raises_not_found(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.deactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=system_admin.id,
            )

        await test_db_session.refresh(system_admin)

        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session,
            system_admin.email,
            order_by=OrderBy.DESC,
        )

        assert system_admin.status == UserStatus.ACTIVE
        assert len(queued_emails) == 0

    async def test_deactivate_user_account_of_another_admin_raises_not_found(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)

        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.deactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=other_admin.id,
            )

        await test_db_session.refresh(other_admin)

        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session,
            other_admin.email,
            order_by=OrderBy.DESC,
        )

        assert other_admin.status == UserStatus.ACTIVE
        assert len(queued_emails) == 0

    async def test_deactivate_user_account_of_unknown_user_raises_not_found(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.deactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=UNKNOWN_USER_ID,
            )


class TestEligibleStatuses:
    @pytest.mark.parametrize(
        ("target_status", "expected_exception"), INELIGIBLE_STATUSES
    )
    async def test_deactivate_user_account_of_ineligible_user_raises_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        target_status: UserStatus,
        expected_exception: type[Exception],
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)
        target_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert target_session is not None
        token_version_before = target_session.access_token_version

        with pytest.raises(expected_exception):
            await user_service.deactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=target_user.id,
            )

        await test_db_session.refresh(target_user)
        await test_db_session.refresh(target_session)

        queued_emails = await email_repository.get_by_recipient_email(
            test_db_session,
            target_user.email,
            order_by=OrderBy.DESC,
        )

        assert target_user.status == target_status

        assert target_session is not None
        assert target_session.access_token_version == token_version_before
        assert len(queued_emails) == 0
