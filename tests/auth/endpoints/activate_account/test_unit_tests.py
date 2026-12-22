from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.repositories import (
    activation as auth_activation_repository,
)
from school_management_system_lite.auth.schemas.public import ActivateAccount
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.auth.utils.exceptions import (
    ExpiredActivationTokenError,
    InvalidActivationTokenError,
    UserNotPendingActivationError,
)
from school_management_system_lite.auth.utils.security import verify_password
from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.core.security import generate_token
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import make_activation, make_user

NEW_PASSWORD = "NewPassword_123!"

SEND_EMAIL_PATH = (
    "school_management_system_lite.auth.services.public.send_account_activated_email"
)

ACTIVATABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

NON_PENDING_STATUSES = tuple(
    user_status
    for user_status in UserStatus
    if user_status != UserStatus.PENDING_ACTIVATION
)


@pytest.fixture
def mock_send_account_activated_email(mocker: MockerFixture) -> AsyncMock:
    return mocker.patch(SEND_EMAIL_PATH, new_callable=AsyncMock)


def _build_payload(activation_token: str) -> ActivateAccount:
    return ActivateAccount(
        activation_token=activation_token,
        new_password=NEW_PASSWORD,
        confirm_password=NEW_PASSWORD,
    )


async def _set_activation_token(
    test_db_session: AsyncSession,
    user: User,
    *,
    expires_at: datetime | None = None,
) -> str:
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user.id
    )

    if activation is None:
        activation = await make_activation(test_db_session, user)

    raw_token, token_hash = generate_token()
    activation.activation_token_hash = token_hash

    if expires_at is not None:
        activation.activation_token_expires_at = expires_at

    await test_db_session.commit()

    return raw_token


async def _read_activation_state(
    test_db_session: AsyncSession, user_id: int
) -> tuple[UserStatus, str | None, str | None]:
    await test_db_session.rollback()
    test_db_session.expire_all()

    user = await user_base_repository.get_by_id(test_db_session, user_id=user_id)
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user_id
    )

    return (
        user.status,
        user.password_hash,
        activation.activation_token_hash if activation else None,
    )


async def _seed_cache(redis_client: Redis, user_id: int) -> tuple[str, str]:
    cache_keys = (
        UsersCacheKeys.student_detailed_response_key_admin(user_id),
        UsersCacheKeys.staff_detailed_response_key_admin(user_id),
    )

    for cache_key in cache_keys:
        await redis_client.set(cache_key, "cached")

    return cache_keys


def _fail_user_commit(
    test_db_session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        test_db_session,
        "commit",
        AsyncMock(side_effect=RuntimeError("commit failure")),
    )


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role", ACTIVATABLE_ROLES, ids=[role.name.lower() for role in ACTIVATABLE_ROLES]
    )
    async def test_activate_account_valid_token_sets_password_and_active_status(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
        role: UserRole,
    ) -> None:
        user = await make_user(
            test_db_session, role=role, status=UserStatus.PENDING_ACTIVATION
        )
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)

        await auth_service_public.activate_account(
            test_db_session, None, _build_payload(raw_token)
        )

        user_status, password_hash, token_hash = await _read_activation_state(
            test_db_session, user_id
        )

        assert user_status == UserStatus.ACTIVE
        assert password_hash is not None
        assert await verify_password(NEW_PASSWORD, password_hash)
        assert token_hash is None

    async def test_activate_account_without_redis_activates_user(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)

        await auth_service_public.activate_account(
            test_db_session, None, _build_payload(raw_token)
        )

        user_status, _, _ = await _read_activation_state(test_db_session, user_id)

        assert user_status == UserStatus.ACTIVE


class TestSideEffects:
    async def test_activate_account_valid_token_deletes_detail_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        raw_token = await _set_activation_token(test_db_session, user)
        cache_keys = await _seed_cache(test_redis_client, user.id)

        await auth_service_public.activate_account(
            test_db_session, test_redis_client, _build_payload(raw_token)
        )

        assert await test_redis_client.exists(*cache_keys) == 0

    async def test_activate_account_valid_token_sends_account_activated_email(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_email = user.email
        raw_token = await _set_activation_token(test_db_session, user)

        await auth_service_public.activate_account(
            test_db_session, None, _build_payload(raw_token)
        )

        mock_send_account_activated_email.assert_called_once_with(to_email=user_email)


class TestFailureHandling:
    async def test_activate_account_unknown_token_raises_invalid_token_error(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        await _set_activation_token(test_db_session, user)
        unknown_token, _ = generate_token()
        state_before = await _read_activation_state(test_db_session, user_id)

        with pytest.raises(InvalidActivationTokenError):
            await auth_service_public.activate_account(
                test_db_session, None, _build_payload(unknown_token)
            )

        assert await _read_activation_state(test_db_session, user_id) == state_before
        mock_send_account_activated_email.assert_not_called()

    async def test_activate_account_expired_token_raises_expired_token_error(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(
            test_db_session,
            user,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )
        state_before = await _read_activation_state(test_db_session, user_id)

        with pytest.raises(ExpiredActivationTokenError):
            await auth_service_public.activate_account(
                test_db_session, None, _build_payload(raw_token)
            )

        assert await _read_activation_state(test_db_session, user_id) == state_before
        mock_send_account_activated_email.assert_not_called()

    @pytest.mark.parametrize(
        "user_status",
        NON_PENDING_STATUSES,
        ids=[user_status.name.lower() for user_status in NON_PENDING_STATUSES],
    )
    async def test_activate_account_non_pending_user_raises_not_pending_error(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
        user_status: UserStatus,
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)
        state_before = await _read_activation_state(test_db_session, user_id)

        with pytest.raises(UserNotPendingActivationError):
            await auth_service_public.activate_account(
                test_db_session, None, _build_payload(raw_token)
            )

        assert await _read_activation_state(test_db_session, user_id) == state_before
        mock_send_account_activated_email.assert_not_called()

    async def test_activate_account_already_used_token_raises_invalid_token_error(
        self,
        test_db_session: AsyncSession,
        mock_send_account_activated_email: AsyncMock,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        raw_token = await _set_activation_token(test_db_session, user)
        payload = _build_payload(raw_token)
        await auth_service_public.activate_account(test_db_session, None, payload)

        with pytest.raises(InvalidActivationTokenError):
            await auth_service_public.activate_account(test_db_session, None, payload)

        mock_send_account_activated_email.assert_called_once()

    async def test_activate_account_commit_failure_persists_nothing(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        mock_send_account_activated_email: AsyncMock,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        user_id = user.id
        raw_token = await _set_activation_token(test_db_session, user)
        cache_keys = await _seed_cache(test_redis_client, user_id)
        state_before = await _read_activation_state(test_db_session, user_id)
        _fail_user_commit(test_db_session, monkeypatch)

        with pytest.raises(RuntimeError):
            await auth_service_public.activate_account(
                test_db_session, test_redis_client, _build_payload(raw_token)
            )

        assert await _read_activation_state(test_db_session, user_id) == state_before
        assert await test_redis_client.exists(*cache_keys) == len(cache_keys)
        mock_send_account_activated_email.assert_not_called()
