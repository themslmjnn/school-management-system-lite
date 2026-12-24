import asyncio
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
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.redis.cache_keys import UserCacheKeys
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_user

UNKNOWN_USER_ID = 999999

ELIGIBLE_USERS = [
    pytest.param(UserRole.DIRECTOR, UserStatus.INACTIVE, id="inactive-director"),
    pytest.param(UserRole.TEACHER, UserStatus.INACTIVE, id="inactive-teacher"),
    pytest.param(UserRole.STUDENT, UserStatus.INACTIVE, id="inactive-student"),
    pytest.param(UserRole.STUDENT, UserStatus.EXPELLED, id="expelled-student"),
    pytest.param(UserRole.STUDENT, UserStatus.GRADUATED, id="graduated-student"),
    pytest.param(UserRole.STUDENT, UserStatus.WITHDRAWN, id="withdrawn-student"),
]

INELIGIBLE_STATUSES = [
    pytest.param(
        UserStatus.ACTIVE, user_exceptions.AccountAlreadyActiveError, id="active"
    ),
    pytest.param(
        UserStatus.PENDING_ACTIVATION,
        user_exceptions.AccountPendingActivationError,
        id="pending_activation",
    ),
]


def _reactivation_cache_keys(user_id: int) -> tuple[str, ...]:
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
    async def test_reactivate_account_of_eligible_user_sets_status_active(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        role: UserRole,
        target_status: UserStatus,
    ) -> None:
        target_user = await make_user(test_db_session, role=role, status=target_status)
        original_password_hash = target_user.password_hash

        await user_service.reactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.ACTIVE
        assert target_user.role == role
        assert target_user.password_hash == original_password_hash


class TestEmailSending:
    async def test_reactivate_account_of_inactive_user_sends_reactivation_email(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )

        await user_service.reactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )
        await asyncio.sleep(0)

        mock_send_admin_account_reactivation_email.assert_awaited_once_with(
            target_user.email, get_settings()
        )


class TestSessionHandling:
    async def test_reactivate_account_of_inactive_user_keeps_token_version(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        target_session = await session_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert target_session is not None
        token_version_before = target_session.access_token_version

        await user_service.reactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )

        await test_db_session.refresh(target_session)

        assert target_session.access_token_version == token_version_before


class TestCacheHandling:
    async def test_reactivate_account_of_inactive_user_deletes_admin_detail_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        cache_keys = _reactivation_cache_keys(target_user.id)

        await _seed_cache(test_redis_client, cache_keys)

        await user_service.reactivate_user_account(
            test_db_session,
            test_redis_client,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )

        assert await test_redis_client.exists(*cache_keys) == 0

    async def test_reactivate_account_of_inactive_user_keeps_self_and_other_user_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        student: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )
        kept_cache_keys = (
            UserCacheKeys.detailed_response_key_self(target_user.id),
            UserCacheKeys.detailed_response_key_self(student.id),
            *_reactivation_cache_keys(student.id),
        )

        await _seed_cache(test_redis_client, kept_cache_keys)

        await user_service.reactivate_user_account(
            test_db_session,
            test_redis_client,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )

        assert await test_redis_client.exists(*kept_cache_keys) == len(kept_cache_keys)

    @pytest.mark.parametrize(
        ("target_status", "expected_exception"), INELIGIBLE_STATUSES
    )
    async def test_reactivate_account_of_ineligible_user_keeps_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        system_admin: User,
        target_status: UserStatus,
        expected_exception: type[Exception],
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)
        cache_keys = _reactivation_cache_keys(target_user.id)

        await _seed_cache(test_redis_client, cache_keys)

        with pytest.raises(expected_exception):
            await user_service.reactivate_user_account(
                test_db_session,
                test_redis_client,
                actor_id=system_admin.id,
                target_user_id=target_user.id,
                settings=get_settings(),
            )

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)


class TestUnexpectedFailureHandling:
    async def test_reactivate_account_with_failed_commit_keeps_cache_and_sends_no_email(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        mocker: MockerFixture,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )

        cache_keys = _reactivation_cache_keys(target_user.id)

        await _seed_cache(test_redis_client, cache_keys)

        mocker.patch.object(
            test_db_session, "commit", side_effect=SQLAlchemyError("Commit failed")
        )

        with pytest.raises(SQLAlchemyError):
            await user_service.reactivate_user_account(
                test_db_session,
                test_redis_client,
                actor_id=system_admin.id,
                target_user_id=target_user.id,
                settings=get_settings(),
            )

        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)

        mock_send_admin_account_reactivation_email.assert_not_called()

    async def test_reactivate_account_with_failing_redis_persists_status(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )

        await user_service.reactivate_user_account(
            test_db_session,
            _make_failing_redis_client(),
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )

        await test_db_session.refresh(target_user)

        assert target_user.status == UserStatus.ACTIVE

    async def test_reactivate_account_with_failing_email_persists_status(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        mock_send_admin_account_reactivation_email.side_effect = RuntimeError(
            "Email provider unavailable"
        )
        target_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.INACTIVE,
        )

        await user_service.reactivate_user_account(
            test_db_session,
            None,
            actor_id=system_admin.id,
            target_user_id=target_user.id,
            settings=get_settings(),
        )
        await asyncio.sleep(0)

        await test_db_session.refresh(target_user)

        mock_send_admin_account_reactivation_email.assert_awaited_once()

        assert target_user.status == UserStatus.ACTIVE


class TestEligibleRoles:
    async def test_reactivate_account_of_own_admin_raises_not_found(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.reactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=system_admin.id,
                settings=get_settings(),
            )

        mock_send_admin_account_reactivation_email.assert_not_called()

    async def test_reactivate_account_of_another_admin_raises_not_found(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(
            test_db_session,
            role=UserRole.SYSTEM_ADMIN,
            status=UserStatus.INACTIVE,
        )

        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.reactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=other_admin.id,
                settings=get_settings(),
            )

        await test_db_session.refresh(other_admin)

        assert other_admin.status == UserStatus.INACTIVE

        mock_send_admin_account_reactivation_email.assert_not_called()

    async def test_reactivate_account_of_unknown_user_raises_not_found(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
    ) -> None:
        with pytest.raises(user_exceptions.UserNotFoundError):
            await user_service.reactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=UNKNOWN_USER_ID,
                settings=get_settings(),
            )

        mock_send_admin_account_reactivation_email.assert_not_called()


class TestEligibleStatuses:
    @pytest.mark.parametrize(
        ("target_status", "expected_exception"), INELIGIBLE_STATUSES
    )
    async def test_reactivate_account_of_ineligible_user_raises_and_changes_nothing(
        self,
        test_db_session: AsyncSession,
        mock_send_admin_account_reactivation_email: AsyncMock,
        system_admin: User,
        target_status: UserStatus,
        expected_exception: type[Exception],
    ) -> None:
        target_user = await make_user(test_db_session, status=target_status)

        with pytest.raises(expected_exception):
            await user_service.reactivate_user_account(
                test_db_session,
                None,
                actor_id=system_admin.id,
                target_user_id=target_user.id,
                settings=get_settings(),
            )

        await test_db_session.refresh(target_user)

        assert target_user.status == target_status

        mock_send_admin_account_reactivation_email.assert_not_called()
