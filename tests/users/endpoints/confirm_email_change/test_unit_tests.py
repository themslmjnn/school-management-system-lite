import asyncio
import itertools
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from sqlalchemy.exc import IntegrityError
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
from school_management_system_lite.core.email import service as email_service
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    email_change as user_email_change_repository,
)
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.schemas import shared as user_schemas_shared
from school_management_system_lite.users.services import shared as user_service_shared
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from tests.factories import (
    make_activation,
    make_email_change,
    make_password_reset,
    make_user,
)

pytestmark = pytest.mark.usefixtures(
    "mock_users_delete_cache_shared", "mock_send_email_changed_notification"
)

NEW_EMAIL = "new_address@example.com"

WRONG_TOKEN = "wrong-token"

CONFIRMABLE_STATUSES = [
    UserStatus.ACTIVE,
    UserStatus.GRADUATED,
    UserStatus.EXPELLED,
    UserStatus.WITHDRAWN,
]
BLOCKED_STATUSES = [UserStatus.INACTIVE, UserStatus.PENDING_ACTIVATION]

ROLE_PAIRS = list(itertools.product(UserRole, repeat=2))


@dataclass(frozen=True)
class _UserState:
    email: str
    role: UserRole
    status: UserStatus
    password_hash: str | None
    access_token_version: int
    pending_new_email: str | None
    pending_token_hash: str | None
    pending_expires_at: datetime | None
    has_password_reset: bool
    has_activation: bool


async def _read_state(test_db_session: AsyncSession, user_id: int) -> _UserState:
    await test_db_session.rollback()

    user = await user_base_repository.get_by_id(test_db_session, user_id=user_id)
    user_session = await auth_session_repository.get_by_user_id(
        test_db_session, user_id
    )
    email_change = await user_email_change_repository.get_by_user_id(
        test_db_session, user_id
    )
    password_reset = await auth_password_reset_repository.get_by_user_id(
        test_db_session, user_id
    )
    activation = await auth_activation_repository.get_by_user_id(
        test_db_session, user_id
    )

    assert user is not None
    assert user_session is not None

    return _UserState(
        email=user.email,
        role=user.role,
        status=user.status,
        password_hash=user.password_hash,
        access_token_version=user_session.access_token_version,
        pending_new_email=email_change.new_email if email_change else None,
        pending_token_hash=(
            email_change.email_change_token_hash if email_change else None
        ),
        pending_expires_at=(
            email_change.email_change_token_expires_at if email_change else None
        ),
        has_password_reset=password_reset is not None,
        has_activation=activation is not None,
    )


async def _confirm(test_db_session: AsyncSession, token: str) -> None:
    await user_service_shared.confirm_email_change(
        test_db_session,
        None,
        user_schemas_shared.ConfirmEmailChange(email_change_token=token),
    )


async def _wait_for_background_emails() -> None:
    pending_tasks = list(email_service._background_tasks)

    if pending_tasks:
        await asyncio.gather(*pending_tasks)


def _assert_no_side_effects(
    mock_delete_cache: AsyncMock, mock_notification: AsyncMock
) -> None:
    mock_delete_cache.assert_not_awaited()
    mock_notification.assert_not_called()


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "user_status",
        CONFIRMABLE_STATUSES,
        ids=[user_status.name.lower() for user_status in CONFIRMABLE_STATUSES],
    )
    async def test_confirm_email_change_valid_token_updates_email_and_keeps_other_fields(
        self, test_db_session: AsyncSession, user_status: UserStatus
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        user_id = user.id

        _, raw_token = await make_email_change(
            test_db_session, user, new_email=NEW_EMAIL
        )

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state.email == NEW_EMAIL
        assert state.role == state_before.role
        assert state.status == state_before.status
        assert state.password_hash == state_before.password_hash

    async def test_confirm_email_change_valid_token_deletes_pending_change(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state.pending_new_email is None
        assert state.pending_token_hash is None
        assert state.pending_expires_at is None

    async def test_confirm_email_change_valid_token_increments_access_token_version(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state.access_token_version == state_before.access_token_version + 1

    async def test_confirm_email_change_valid_token_leaves_other_user_unchanged(
        self, test_db_session: AsyncSession, student: User, teacher: User
    ) -> None:
        user_id = student.id
        other_user_id = teacher.id

        _, raw_token = await make_email_change(test_db_session, student)

        await make_email_change(test_db_session, teacher)
        await make_password_reset(test_db_session, student)
        await make_password_reset(test_db_session, teacher)
        await test_db_session.commit()

        other_state_before = await _read_state(test_db_session, other_user_id)

        await _confirm(test_db_session, raw_token)

        other_state = await _read_state(test_db_session, other_user_id)
        state = await _read_state(test_db_session, user_id)

        assert other_state == other_state_before
        assert state.pending_new_email is None
        assert not state.has_password_reset

    async def test_confirm_email_change_valid_token_deletes_pending_password_reset(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await make_password_reset(test_db_session, student)
        await test_db_session.commit()

        await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert not state.has_password_reset

    async def test_confirm_email_change_valid_token_deletes_pending_activation(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await make_activation(test_db_session, student)
        await test_db_session.commit()

        await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert not state.has_activation


class TestSideEffects:
    async def test_confirm_email_change_valid_token_deletes_admin_and_self_cache_keys(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        await _confirm(test_db_session, raw_token)

        cache_keys = user_service_shared.UsersCacheKeys
        delete_call = mock_users_delete_cache_shared.await_args

        mock_users_delete_cache_shared.assert_awaited_once()

        assert delete_call is not None
        assert delete_call.args[0] is None
        assert set(delete_call.args[1:]) == {
            cache_keys.student_detailed_response_key_admin(user_id),
            cache_keys.staff_detailed_response_key_admin(user_id),
            cache_keys.detailed_response_key_self(user_id),
        }

    async def test_confirm_email_change_valid_token_notifies_old_address_of_change(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        old_email = student.email

        _, raw_token = await make_email_change(
            test_db_session, student, new_email=NEW_EMAIL
        )

        await test_db_session.commit()

        await _confirm(test_db_session, raw_token)
        await _wait_for_background_emails()

        mock_send_email_changed_notification.assert_awaited_once_with(
            old_email, NEW_EMAIL
        )


class TestDBConstraintsHandling:
    @pytest.mark.parametrize(
        ("owner_role", "requester_role"),
        ROLE_PAIRS,
        ids=[
            f"owner_{owner_role.name.lower()}-requester_{requester_role.name.lower()}"
            for owner_role, requester_role in ROLE_PAIRS
        ],
    )
    async def test_confirm_email_change_email_taken_raises_email_already_taken(
        self,
        test_db_session: AsyncSession,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
        owner_role: UserRole,
        requester_role: UserRole,
    ) -> None:
        owner = await make_user(test_db_session, role=owner_role)
        requester = await make_user(test_db_session, role=requester_role)
        requester_id = requester.id
        taken_email = owner.email

        _, raw_token = await make_email_change(
            test_db_session, requester, new_email=taken_email
        )

        await make_password_reset(test_db_session, requester)
        await make_activation(test_db_session, requester)
        await test_db_session.commit()

        state_before = await _read_state(test_db_session, requester_id)

        with pytest.raises(user_exceptions.EmailAlreadyTakenError):
            await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, requester_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )


class TestFailureHandling:
    async def test_confirm_email_change_unrelated_integrity_error_is_reraised(
        self,
        test_db_session: AsyncSession,
        student: User,
        mocker: MockerFixture,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(test_db_session, student)

        await make_password_reset(test_db_session, student)
        await make_activation(test_db_session, student)
        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)
        integrity_error = IntegrityError(
            "UPDATE users", {}, Exception("unrelated constraint")
        )

        mocker.patch.object(
            test_db_session,
            "commit",
            new_callable=AsyncMock,
            side_effect=integrity_error,
        )

        with pytest.raises(IntegrityError) as raised_error:
            await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert raised_error.value is integrity_error
        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )


class TestRejectedRequests:
    @pytest.mark.parametrize(
        "submitted_token",
        [WRONG_TOKEN, ""],
        ids=["random_string", "empty_string"],
    )
    async def test_confirm_email_change_unknown_token_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
        submitted_token: str,
    ) -> None:
        user_id = student.id

        await make_email_change(test_db_session, student)
        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, submitted_token)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )

    async def test_confirm_email_change_stored_hash_as_token_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        user_id = student.id

        email_change, _ = await make_email_change(test_db_session, student)
        stored_hash = email_change.email_change_token_hash

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, stored_hash)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )

    async def test_confirm_email_change_no_pending_change_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        user_id = student.id

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, WRONG_TOKEN)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )

    async def test_confirm_email_change_reused_token_raises_invalid_token(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(
            test_db_session, student, new_email=NEW_EMAIL
        )

        await test_db_session.commit()
        await _confirm(test_db_session, raw_token)

        state_after_first_use = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state == state_after_first_use

    async def test_confirm_email_change_expired_token_raises_expired_and_keeps_request(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        user_id = student.id

        _, raw_token = await make_email_change(
            test_db_session,
            student,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.ExpiredEmailChangeTokenError):
            await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )

    async def test_confirm_email_change_wrong_token_on_expired_request_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        user_id = student.id

        await make_email_change(
            test_db_session,
            student,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, WRONG_TOKEN)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )

    @pytest.mark.parametrize(
        "user_status",
        BLOCKED_STATUSES,
        ids=[user_status.name.lower() for user_status in BLOCKED_STATUSES],
    )
    async def test_confirm_email_change_blocked_status_raises_invalid_token_and_keeps_request(
        self,
        test_db_session: AsyncSession,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
        user_status: UserStatus,
    ) -> None:
        user = await make_user(test_db_session, status=user_status)
        user_id = user.id

        _, raw_token = await make_email_change(
            test_db_session, user, new_email=NEW_EMAIL
        )

        await test_db_session.commit()

        state_before = await _read_state(test_db_session, user_id)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await _confirm(test_db_session, raw_token)

        state = await _read_state(test_db_session, user_id)

        assert state == state_before

        _assert_no_side_effects(
            mock_users_delete_cache_shared, mock_send_email_changed_notification
        )
