import re
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.password_reset import UserPasswordReset
from school_management_system_lite.auth.repositories import (
    password_reset as auth_password_reset_repository,
)
from school_management_system_lite.auth.schemas.public import ForgotPassword
from school_management_system_lite.auth.services import public as auth_service_public
from school_management_system_lite.core.config import get_settings
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.security import verify_token
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.models import Email
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.utils.enums import UserStatus
from tests.factories import make_password_reset, make_user

SETTINGS = get_settings()

ELIGIBLE_STATUSES = tuple(
    user_status
    for user_status in UserStatus
    if user_status != UserStatus.PENDING_ACTIVATION
)

CREATED_MODELS = (UserPasswordReset, Email)

UNKNOWN_EMAIL = "unknown_user@example.com"

RESET_LINK_TOKEN_PATTERN = re.compile(r"/reset-password\?token=([A-Za-z0-9_-]+)")


async def _count_rows(test_db_session: AsyncSession, model: type[Base]) -> int:
    return await test_db_session.scalar(select(func.count()).select_from(model)) or 0


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "user_status",
        ELIGIBLE_STATUSES,
        ids=[user_status.name.lower() for user_status in ELIGIBLE_STATUSES],
    )
    async def test_forgot_password_eligible_status_stores_reset_hash_with_expiry_in_window(
        self, test_db_session: AsyncSession, user_status: UserStatus
    ) -> None:
        expiry_window = timedelta(minutes=SETTINGS.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES)
        user = await make_user(test_db_session, status=user_status)
        payload = ForgotPassword(email=user.email)

        time_before_call = datetime.now(UTC)
        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)
        time_after_call = datetime.now(UTC)

        reset_row = await auth_password_reset_repository.get_by_user_id(
            test_db_session, user.id
        )

        assert reset_row is not None
        assert reset_row.user_id == user.id
        assert reset_row.password_reset_token_hash

        assert (
            time_before_call + expiry_window
            <= reset_row.password_reset_token_expires_at
            <= time_after_call + expiry_window
        )

    async def test_forgot_password_unnormalized_email_creates_reset_row(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        payload = ForgotPassword(email=f"  {user.email.upper()}  ")

        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)

        reset_row = await auth_password_reset_repository.get_by_user_id(
            test_db_session, user.id
        )

        assert reset_row is not None

    async def test_forgot_password_existing_reset_row_replaces_hash_and_expiry(
        self, test_db_session: AsyncSession
    ) -> None:
        expiry_window = timedelta(minutes=SETTINGS.PASSWORD_RESET_TOKEN_EXPIRES_MINUTES)
        user = await make_user(test_db_session)
        reset_row = await make_password_reset(test_db_session, user)
        old_token_hash = reset_row.password_reset_token_hash
        payload = ForgotPassword(email=user.email)

        time_before_call = datetime.now(UTC)
        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)
        time_after_call = datetime.now(UTC)

        await test_db_session.refresh(reset_row)

        assert await _count_rows(test_db_session, UserPasswordReset) == 1
        assert reset_row.password_reset_token_hash != old_token_hash

        assert (
            time_before_call + expiry_window
            <= reset_row.password_reset_token_expires_at
            <= time_after_call + expiry_window
        )


class TestEmailRow:
    async def test_forgot_password_eligible_user_queues_reset_email(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        payload = ForgotPassword(email=user.email)

        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)

        email_rows = await email_repository.get_by_recipient_email(
            test_db_session, user.email, order_by=OrderBy.DESC
        )

        assert len(email_rows) == 1

        email_row = email_rows[0]

        assert email_row.recipient_email == user.email

        assert email_row.subject
        assert email_row.html_body

        assert email_row.email_type == EmailType.FORGOT_PASSWORD_REQUEST
        assert email_row.status == EmailStatus.PENDING

        assert email_row.retry_count == 0
        assert email_row.max_retries == 3

        assert email_row.scheduled_for is not None
        assert email_row.last_error is None
        assert email_row.sent_at is None
        assert email_row.triggered_by == user.id

    async def test_forgot_password_token_in_email_matches_stored_hash(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session)
        payload = ForgotPassword(email=user.email)

        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)

        reset_row = await auth_password_reset_repository.get_by_user_id(
            test_db_session, user.id
        )
        email_rows = await email_repository.get_by_recipient_email(
            test_db_session, user.email, order_by=OrderBy.DESC
        )

        assert reset_row is not None
        assert len(email_rows) == 1

        token_match = RESET_LINK_TOKEN_PATTERN.search(email_rows[0].html_body)

        assert token_match is not None
        assert verify_token(token_match.group(1), reset_row.password_reset_token_hash)


class TestRoleRestrictions:
    async def test_forgot_password_unknown_email_creates_nothing(
        self, test_db_session: AsyncSession
    ) -> None:
        payload = ForgotPassword(email=UNKNOWN_EMAIL)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before

    async def test_forgot_password_pending_activation_user_creates_nothing(
        self, test_db_session: AsyncSession
    ) -> None:
        user = await make_user(test_db_session, status=UserStatus.PENDING_ACTIVATION)
        payload = ForgotPassword(email=user.email)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        await auth_service_public.forgot_password(test_db_session, payload, SETTINGS)

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert row_counts_after == row_counts_before
