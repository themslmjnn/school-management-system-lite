import re
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import pytest
from pytest_mock import MockerFixture
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.security import verify_token
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.email_change import UserEmailChange
from school_management_system_lite.users.repositories import (
    email_change as user_email_change_repository,
)
from school_management_system_lite.users.repositories import (
    user as user_base_repository,
)
from school_management_system_lite.users.schemas.shared import UpdateMyEmail
from school_management_system_lite.users.services import shared as user_service_shared
from school_management_system_lite.users.utils.exceptions import (
    EmailAlreadyTakenError,
    EmailChangeRequestInProgressError,
    UserNotFoundError,
)
from tests.factories import make_email_change, make_user

CURRENT_EMAIL = "current_email@gmail.com"
NEW_EMAIL = "new_email@gmail.com"
PENDING_EMAIL = "pending_email@gmail.com"
TAKEN_EMAIL = "taken_email@gmail.com"

UNKNOWN_USER_ID = 999999

EMAIL_CHANGE_SUBJECT = "Confirm your new SMS Lite email address"
EMAIL_CHANGE_TOKEN_PATTERN = re.compile(
    r"/me/email-confirmation\?token=([A-Za-z0-9_-]+)"
)
EMAIL_CHANGE_LOOKUP_PATH = (
    "school_management_system_lite.users.services.shared"
    ".email_change_repository.get_by_user_id"
)

SETTINGS = get_settings()


def _request_values(email_change: UserEmailChange) -> tuple[str, str, datetime]:
    return (
        email_change.new_email,
        email_change.email_change_token_hash,
        email_change.email_change_token_expires_at,
    )


async def _get_queued_emails(
    test_db_session: AsyncSession, recipient_email: str
) -> list[Email]:
    return await email_repository.get_by_recipient_email(
        test_db_session,
        recipient_email,
        email_type=frozenset({EmailType.EMAIL_CHANGE_REQUEST}),
        status=EmailStatus.PENDING,
        order_by=OrderBy.DESC,
    )


class TestSuccess:
    async def test_request_email_change_new_address_saves_request_and_queues_email(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, email=CURRENT_EMAIL)
        user_id = user.id

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await _get_queued_emails(test_db_session, NEW_EMAIL)
        stored_user = await user_base_repository.get_by_id(
            test_db_session, user_id=user_id
        )

        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert len(queued_emails) == 1
        assert queued_emails[0].recipient_email == NEW_EMAIL
        assert queued_emails[0].subject == EMAIL_CHANGE_SUBJECT
        assert queued_emails[0].triggered_by == user_id
        assert stored_user is not None
        assert stored_user.email == CURRENT_EMAIL

    async def test_request_email_change_new_address_emails_token_matching_hash(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        user_id = user.id

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )
        queued_emails = await _get_queued_emails(test_db_session, NEW_EMAIL)

        assert email_change is not None
        assert len(queued_emails) == 1

        token_match = EMAIL_CHANGE_TOKEN_PATTERN.search(queued_emails[0].html_body)

        assert token_match is not None
        assert token_match.group(1) != email_change.email_change_token_hash
        assert verify_token(token_match.group(1), email_change.email_change_token_hash)

    async def test_request_email_change_new_address_sets_expiry_from_settings(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        user_id = user.id

        await test_db_session.commit()

        token_lifetime = timedelta(minutes=SETTINGS.EMAIL_CHANGE_TOKEN_EXPIRES_MINUTES)

        started_at = datetime.now(UTC)
        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
        )
        finished_at = datetime.now(UTC)

        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is not None
        assert (
            started_at + token_lifetime
            <= email_change.email_change_token_expires_at
            <= finished_at + token_lifetime
        )

    async def test_request_email_change_existing_request_replaces_it(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        user_id = user.id

        _, old_raw_token = await make_email_change(
            test_db_session,
            user,
            new_email=PENDING_EMAIL,
            expires_at=datetime.now(UTC) - timedelta(minutes=1),
        )

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is not None
        assert email_change.new_email == NEW_EMAIL
        assert not verify_token(old_raw_token, email_change.email_change_token_hash)
        assert email_change.email_change_token_expires_at > datetime.now(UTC)
        assert len(await _get_queued_emails(test_db_session, NEW_EMAIL)) == 1

    async def test_request_email_change_address_pending_elsewhere_saves_request(
        self, test_db_session: AsyncSession
    ) -> None:
        other_user = await make_user(test_db_session)
        requester = await make_user(test_db_session)

        other_user_id, requester_id = other_user.id, requester.id

        other_request, _ = await make_email_change(
            test_db_session, other_user, new_email=NEW_EMAIL
        )
        original_values = _request_values(other_request)

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, requester_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        requester_request = await user_email_change_repository.get_by_user_id(
            test_db_session, requester_id
        )
        stored_other_request = await user_email_change_repository.get_by_user_id(
            test_db_session, other_user_id
        )

        assert requester_request is not None
        assert requester_request.new_email == NEW_EMAIL
        assert stored_other_request is not None
        assert _request_values(stored_other_request) == original_values


class TestNoChange:
    async def test_request_email_change_current_email_saves_nothing(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, email=CURRENT_EMAIL)
        user_id = user.id

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=CURRENT_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is None
        assert await _get_queued_emails(test_db_session, CURRENT_EMAIL) == []

    async def test_request_email_change_current_email_keeps_pending_request(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, email=CURRENT_EMAIL)
        user_id = user.id

        pending_request, _ = await make_email_change(
            test_db_session, user, new_email=PENDING_EMAIL
        )
        original_values = _request_values(pending_request)

        await test_db_session.commit()

        await user_service_shared.request_email_change(
            test_db_session, user_id, UpdateMyEmail(new_email=CURRENT_EMAIL), SETTINGS
        )
        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is not None
        assert _request_values(email_change) == original_values


class TestDBConstraints:
    async def test_request_email_change_concurrent_first_request_raises_in_progress(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        user_id = user.id

        saved_request, _ = await make_email_change(
            test_db_session, user, new_email=PENDING_EMAIL
        )
        saved_values = _request_values(saved_request)

        await test_db_session.commit()

        with (
            patch(EMAIL_CHANGE_LOOKUP_PATH, new=AsyncMock(return_value=None)),
            pytest.raises(EmailChangeRequestInProgressError),
        ):
            await user_service_shared.request_email_change(
                test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
            )

        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is not None
        assert _request_values(email_change) == saved_values
        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []


class TestFailureHandling:
    async def test_request_email_change_unrelated_integrity_error_re_raises_and_saves_nothing(
        self, test_db_session: AsyncSession, mocker: MockerFixture
    ) -> None:
        user = await make_user(test_db_session)
        user_id = user.id

        await test_db_session.commit()

        mocker.patch.object(
            test_db_session,
            "commit",
            new_callable=AsyncMock,
            side_effect=IntegrityError("INSERT", {}, Exception("unrelated failure")),
        )

        with pytest.raises(IntegrityError):
            await user_service_shared.request_email_change(
                test_db_session, user_id, UpdateMyEmail(new_email=NEW_EMAIL), SETTINGS
            )

        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is None
        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []


class TestRejectedRequests:
    async def test_request_email_change_unknown_user_raises_user_not_found(
        self, test_db_session: AsyncSession
    ) -> None:
        with pytest.raises(UserNotFoundError):
            await user_service_shared.request_email_change(
                test_db_session,
                UNKNOWN_USER_ID,
                UpdateMyEmail(new_email=NEW_EMAIL),
                SETTINGS,
            )

        assert await _get_queued_emails(test_db_session, NEW_EMAIL) == []

    async def test_request_email_change_taken_email_raises_and_saves_nothing(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, email=TAKEN_EMAIL)
        user = await make_user(test_db_session)
        user_id = user.id

        await test_db_session.commit()

        with pytest.raises(EmailAlreadyTakenError):
            await user_service_shared.request_email_change(
                test_db_session, user_id, UpdateMyEmail(new_email=TAKEN_EMAIL), SETTINGS
            )

        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is None
        assert await _get_queued_emails(test_db_session, TAKEN_EMAIL) == []

    async def test_request_email_change_taken_email_keeps_pending_request(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, email=TAKEN_EMAIL)
        user = await make_user(test_db_session)
        user_id = user.id

        pending_request, _ = await make_email_change(
            test_db_session, user, new_email=PENDING_EMAIL
        )
        original_values = _request_values(pending_request)

        await test_db_session.commit()

        with pytest.raises(EmailAlreadyTakenError):
            await user_service_shared.request_email_change(
                test_db_session, user_id, UpdateMyEmail(new_email=TAKEN_EMAIL), SETTINGS
            )

        await test_db_session.rollback()

        email_change = await user_email_change_repository.get_by_user_id(
            test_db_session, user_id
        )

        assert email_change is not None
        assert _request_values(email_change) == original_values
        assert await _get_queued_emails(test_db_session, TAKEN_EMAIL) == []
