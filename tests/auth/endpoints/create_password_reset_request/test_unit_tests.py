import re
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.services import (
    system_admin as auth_service_admin,
)
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.security import verify_token
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from school_management_system_lite.users.utils.exceptions import (
    UserNotFoundError,
    UserPendingActivationError,
)
from tests.factories import make_password_reset, make_user

SETTINGS = get_settings()

UNKNOWN_USER_ID = 999_999
UNKNOWN_ACTOR_ID = 999_999_999

CREATED_MODELS = (UserPasswordReset, Email)

ELIGIBLE_USER_CASES = [
    pytest.param(UserRole.DIRECTOR, UserStatus.ACTIVE, id="active-director"),
    pytest.param(UserRole.TEACHER, UserStatus.ACTIVE, id="active-teacher"),
    pytest.param(UserRole.STUDENT, UserStatus.ACTIVE, id="active-student"),
    pytest.param(UserRole.TEACHER, UserStatus.INACTIVE, id="inactive-teacher"),
    pytest.param(UserRole.STUDENT, UserStatus.GRADUATED, id="graduated-student"),
    pytest.param(UserRole.STUDENT, UserStatus.WITHDRAWN, id="withdrawn-student"),
    pytest.param(UserRole.STUDENT, UserStatus.EXPELLED, id="expelled-student"),
]


async def _count_rows(test_db_session: AsyncSession, model: type[Base]) -> int:
    return await test_db_session.scalar(select(func.count()).select_from(model)) or 0


async def _get_queued_reset_emails(
    test_db_session: AsyncSession, recipient_email: str
) -> Sequence[Email]:
    return await email_repository.get_by_recipient_email(
        test_db_session,
        recipient_email,
        email_type=frozenset({EmailType.ADMIN_PASSWORD_RESET}),
        status=EmailStatus.PENDING,
        order_by=OrderBy.DESC,
    )


def _extract_reset_token(html_body: str) -> str:
    link_prefix = f"{SETTINGS.APP_URL}/reset-password?token="
    token_match = re.search(re.escape(link_prefix) + r"([\w-]+)", html_body)

    assert token_match is not None

    return token_match.group(1)


class TestSuccessFlow:
    @pytest.mark.parametrize(["role", "user_status"], ELIGIBLE_USER_CASES)
    async def test_create_password_reset_request_eligible_user_saves_request_and_queues_email(
        self,
        test_db_session: AsyncSession,
        system_admin: User,
        role: UserRole,
        user_status: UserStatus,
    ) -> None:
        target_user = await make_user(test_db_session, role=role, status=user_status)

        await auth_service_admin.create_password_reset_request(
            test_db_session, system_admin.id, target_user.id, SETTINGS
        )
        await test_db_session.rollback()

        password_reset = await auth_password_reset_repository.get_by_user_id(
            test_db_session, target_user.id
        )
        queued_emails = await _get_queued_reset_emails(
            test_db_session, target_user.email
        )
        await test_db_session.refresh(target_user)

        assert password_reset is not None
        assert len(queued_emails) == 1
        assert target_user.status == user_status


class TestPasswordResetRow:
    async def test_create_password_reset_request_valid_user_stores_hash_with_expiry_in_window(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        token_lifetime = timedelta(
            minutes=SETTINGS.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES
        )

        time_before_call = datetime.now(UTC)
        await auth_service_admin.create_password_reset_request(
            test_db_session, system_admin.id, target_user.id, SETTINGS
        )
        time_after_call = datetime.now(UTC)

        password_reset = await auth_password_reset_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert password_reset is not None
        assert password_reset.user_id == target_user.id
        assert password_reset.password_reset_token_hash
        assert (
            time_before_call + token_lifetime
            <= password_reset.password_reset_token_expires_at
            <= time_after_call + token_lifetime
        )

    async def test_create_password_reset_request_existing_request_replaces_token_and_expiry(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        existing_reset = await make_password_reset(test_db_session, target_user)
        existing_reset_id = existing_reset.id
        old_token_hash = existing_reset.password_reset_token_hash
        token_lifetime = timedelta(
            minutes=SETTINGS.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES
        )

        time_before_call = datetime.now(UTC)
        await auth_service_admin.create_password_reset_request(
            test_db_session, system_admin.id, target_user.id, SETTINGS
        )
        time_after_call = datetime.now(UTC)
        await test_db_session.rollback()

        test_db_session.expire(existing_reset)
        password_reset = await auth_password_reset_repository.get_by_user_id(
            test_db_session, target_user.id
        )

        assert password_reset is not None
        assert password_reset.id == existing_reset_id
        assert password_reset.password_reset_token_hash != old_token_hash
        assert (
            time_before_call + token_lifetime
            <= password_reset.password_reset_token_expires_at
            <= time_after_call + token_lifetime
        )
        assert time_before_call <= password_reset.updated_at <= time_after_call


class TestEmailRowCreation:
    async def test_create_password_reset_request_valid_user_queues_password_reset_email(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)

        await auth_service_admin.create_password_reset_request(
            test_db_session, system_admin.id, target_user.id, SETTINGS
        )

        queued_emails = await _get_queued_reset_emails(
            test_db_session, target_user.email
        )

        assert len(queued_emails) == 1

        queued_email = queued_emails[0]

        assert queued_email.recipient_email == target_user.email
        assert queued_email.subject
        assert queued_email.html_body
        assert queued_email.email_type == EmailType.ADMIN_PASSWORD_RESET
        assert queued_email.status == EmailStatus.PENDING
        assert queued_email.retry_count == 0
        assert queued_email.max_retries == 3
        assert queued_email.scheduled_for is not None
        assert queued_email.last_error is None
        assert queued_email.sent_at is None
        assert queued_email.triggered_by == system_admin.id

    async def test_create_password_reset_request_valid_user_emails_token_matching_stored_hash(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)

        await auth_service_admin.create_password_reset_request(
            test_db_session, system_admin.id, target_user.id, SETTINGS
        )

        password_reset = await auth_password_reset_repository.get_by_user_id(
            test_db_session, target_user.id
        )
        queued_emails = await _get_queued_reset_emails(
            test_db_session, target_user.email
        )

        assert password_reset is not None
        assert len(queued_emails) == 1

        emailed_token = _extract_reset_token(queued_emails[0].html_body)

        assert verify_token(emailed_token, password_reset.password_reset_token_hash)


class TestFailureHandling:
    async def test_create_password_reset_request_unknown_actor_id_raises_integrity_error_and_persists_nothing(
        self, test_db_session: AsyncSession
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        await test_db_session.commit()
        target_user_id = target_user.id
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        with pytest.raises(IntegrityError):
            await auth_service_admin.create_password_reset_request(
                test_db_session, UNKNOWN_ACTOR_ID, target_user_id, SETTINGS
            )
        await test_db_session.rollback()

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before


class TestUserRestrictions:
    async def test_create_password_reset_request_unknown_user_id_raises_not_found_error(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        with pytest.raises(UserNotFoundError):
            await auth_service_admin.create_password_reset_request(
                test_db_session, system_admin.id, UNKNOWN_USER_ID, SETTINGS
            )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before

    async def test_create_password_reset_request_system_admin_target_raises_not_found_error(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        target_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        with pytest.raises(UserNotFoundError):
            await auth_service_admin.create_password_reset_request(
                test_db_session, system_admin.id, target_admin.id, SETTINGS
            )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before

    async def test_create_password_reset_request_pending_activation_user_raises_pending_activation_error(
        self, test_db_session: AsyncSession, system_admin: User
    ) -> None:
        pending_user = await make_user(
            test_db_session,
            role=UserRole.TEACHER,
            status=UserStatus.PENDING_ACTIVATION,
        )
        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        with pytest.raises(UserPendingActivationError):
            await auth_service_admin.create_password_reset_request(
                test_db_session, system_admin.id, pending_user.id, SETTINGS
            )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before
