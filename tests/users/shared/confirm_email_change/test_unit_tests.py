import itertools
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock

import pytest
from pytest_mock import MockerFixture
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.session import UserSession
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas import shared as user_schemas_shared
from school_management_system_lite.users.services import shared as user_service_shared
from school_management_system_lite.users.utils import exceptions as user_exceptions
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_email_change, make_user
from tests.helpers import read_email_change_state, wait_for_background_emails

pytestmark = pytest.mark.usefixtures(
    "mock_users_delete_cache_shared", "mock_send_email_changed_notification"
)

NEW_EMAIL = "new_address@example.com"

ROLE_PAIRS = list(itertools.product(UserRole, repeat=2))


async def confirm(test_db_session: AsyncSession, user_id: int, token: str) -> None:
    await user_service_shared.confirm_email_change(
        test_db_session,
        None,
        None,
        user_id,
        user_schemas_shared.ConfirmEmailChange(email_change_token=token),
    )


class TestConfirmEmailChangeSuccess:
    async def test_confirm_email_change_valid_token_updates_user_email(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        _, raw_token = await make_email_change(
            test_db_session, student, new_email=NEW_EMAIL
        )
        await test_db_session.commit()

        await confirm(test_db_session, student.id, raw_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state.email == NEW_EMAIL

    async def test_confirm_email_change_valid_token_deletes_pending_change(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        await confirm(test_db_session, student.id, raw_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state.pending_new_email is None
        assert state.pending_token_hash is None

    async def test_confirm_email_change_valid_token_revokes_user_session(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)
        user_session = (
            await test_db_session.execute(
                select(UserSession).where(UserSession.user_id == student.id)
            )
        ).scalar_one()

        user_session.refresh_token_hash = "refresh-token-hash"
        user_session.refresh_token_expires_at = datetime.now(UTC) + timedelta(days=1)

        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)

        await confirm(test_db_session, student.id, raw_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state.access_token_version == state_before.access_token_version + 1
        assert state.refresh_token_hash is None
        assert state.refresh_token_expires_at is None

    async def test_confirm_email_change_valid_token_leaves_other_user_unchanged(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        other_user = await make_user(test_db_session)
        _, raw_token = await make_email_change(test_db_session, student)

        await make_email_change(test_db_session, other_user)
        await test_db_session.commit()

        other_state_before = await read_email_change_state(
            test_db_session, other_user.id
        )

        await confirm(test_db_session, student.id, raw_token)

        other_state = await read_email_change_state(test_db_session, other_user.id)

        assert other_state == other_state_before

    async def test_confirm_email_change_valid_token_invalidates_admin_and_self_cache(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)
        await test_db_session.commit()

        await confirm(test_db_session, student.id, raw_token)

        cache_keys = user_service_shared.UsersCacheKeys
        mock_users_delete_cache_shared.assert_awaited_once()

        delete_call = mock_users_delete_cache_shared.await_args

        assert delete_call is not None

        deleted_keys = delete_call.args[1:]

        assert set(deleted_keys) == {
            cache_keys.detailed_staff_response_key_admin(student.id),
            cache_keys.detailed_student_response_key_admin(student.id),
            cache_keys.detailed_response_key_self(student.id),
        }

    async def test_confirm_email_change_valid_token_notifies_with_both_addresses(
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

        await confirm(test_db_session, student.id, raw_token)
        await wait_for_background_emails()

        mock_send_email_changed_notification.assert_awaited_once_with(
            None, old_email, NEW_EMAIL
        )

    async def test_confirm_email_change_reused_token_raises_pending_change_not_found(
        self, test_db_session: AsyncSession, student: User
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)
        await test_db_session.commit()
        await confirm(test_db_session, student.id, raw_token)

        with pytest.raises(user_exceptions.PendingEmailChangeNotFoundError):
            await confirm(test_db_session, student.id, raw_token)


class TestConfirmEmailChangeRejected:
    async def test_confirm_email_change_unknown_user_raises_user_not_found(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)

        with pytest.raises(user_exceptions.UserNotFoundError):
            await confirm(test_db_session, student.id + 1_000_000, raw_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    async def test_confirm_email_change_no_pending_change_raises_not_found(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)

        with pytest.raises(user_exceptions.PendingEmailChangeNotFoundError):
            await confirm(test_db_session, student.id, "any-token")

        state = await read_email_change_state(test_db_session, student.id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    @pytest.mark.parametrize(
        "use_correct_token",
        [True, False],
        ids=["correct_token", "wrong_token"],
    )
    async def test_confirm_email_change_expired_request_raises_token_expired(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
        use_correct_token: bool,
    ) -> None:
        _, raw_token = await make_email_change(
            test_db_session,
            student,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)
        submitted_token = raw_token if use_correct_token else "wrong-token"

        with pytest.raises(user_exceptions.EmailChangeTokenExpiredError):
            await confirm(test_db_session, student.id, submitted_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    @pytest.mark.parametrize(
        "build_token",
        [
            lambda stored_hash: "wrong-token",
            lambda stored_hash: "",
            lambda stored_hash: stored_hash,
        ],
        ids=["random_string", "empty_string", "stored_hash"],
    )
    async def test_confirm_email_change_invalid_token_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
        build_token: Callable[[str], str],
    ) -> None:
        email_change, _ = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)
        submitted_token = build_token(email_change.email_change_token_hash)

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await confirm(test_db_session, student.id, submitted_token)

        state = await read_email_change_state(test_db_session, student.id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    async def test_confirm_email_change_other_users_token_raises_invalid_token(
        self,
        test_db_session: AsyncSession,
        student: User,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        other_user = await make_user(test_db_session)
        await make_email_change(test_db_session, student)
        _, other_raw_token = await make_email_change(test_db_session, other_user)

        await test_db_session.commit()

        state_before = await read_email_change_state(test_db_session, student.id)
        other_state_before = await read_email_change_state(
            test_db_session, other_user.id
        )

        with pytest.raises(user_exceptions.InvalidEmailChangeTokenError):
            await confirm(test_db_session, student.id, other_raw_token)

        state = await read_email_change_state(test_db_session, student.id)
        other_state = await read_email_change_state(test_db_session, other_user.id)

        assert state == state_before
        assert other_state == other_state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    @pytest.mark.parametrize(
        ("owner_role", "requester_role"),
        ROLE_PAIRS,
        ids=[
            f"owner_{owner.name.lower()}-requester_{requester.name.lower()}"
            for owner, requester in ROLE_PAIRS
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
        _, raw_token = await make_email_change(
            test_db_session, requester, new_email=owner.email
        )

        await test_db_session.commit()
        # The rollback expires the ORM objects, so keep the ID beforehand.
        requester_id = requester.id
        state_before = await read_email_change_state(test_db_session, requester_id)

        with pytest.raises(user_exceptions.EmailAlreadyTakenError):
            await confirm(test_db_session, requester_id, raw_token)

        state = await read_email_change_state(test_db_session, requester_id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()

    async def test_confirm_email_change_unrelated_integrity_error_is_reraised(
        self,
        test_db_session: AsyncSession,
        student: User,
        mocker: MockerFixture,
        mock_users_delete_cache_shared: AsyncMock,
        mock_send_email_changed_notification: AsyncMock,
    ) -> None:
        _, raw_token = await make_email_change(test_db_session, student)

        await test_db_session.commit()

        student_id = student.id
        state_before = await read_email_change_state(test_db_session, student_id)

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
            await confirm(test_db_session, student_id, raw_token)

        assert raised_error.value is integrity_error

        state = await read_email_change_state(test_db_session, student_id)

        assert state == state_before

        mock_users_delete_cache_shared.assert_not_awaited()
        mock_send_email_changed_notification.assert_not_called()
