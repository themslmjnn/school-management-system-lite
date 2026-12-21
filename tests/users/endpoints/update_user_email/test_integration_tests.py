import itertools

import pytest
from fastapi import status
from httpx import AsyncClient
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.utils.exceptions import (
    InvalidAccessTokenError,
)
from school_management_system_lite.core.exceptions.exceptions import (
    AccessDeniedError,
)
from school_management_system_lite.core.redis.cache_keys import UsersCacheKeys
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.emails import repository as email_repository
from school_management_system_lite.emails.utils.enums import EmailStatus, EmailType
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.exceptions import (
    EmailAlreadyTakenError,
    UserNotFoundError,
)
from tests.factories import make_user
from tests.helpers import make_auth_header

pytestmark = pytest.mark.usefixtures("test_redis_client", "limiter_on")

NEW_EMAIL = "updated_email@gmail.com"
OVERRIDE_EMAIL_SUBJECT = "Your email address has been updated"

UNKNOWN_USER_ID = 999999

RATE_LIMIT_PER_MINUTE = 7

NON_ADMIN_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)
TARGETABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

EXISTING_AND_TARGET_ROLE_PAIRS = [
    pytest.param(
        existing_role,
        target_role,
        id=f"{existing_role.name.lower()}_exists-{target_role.name.lower()}_updated",
    )
    for existing_role, target_role in itertools.product(TARGETABLE_ROLES, repeat=2)
]

INVALID_BODIES = [
    pytest.param({"email": "not-an-email"}, "body -> email", id="invalid_email"),
    pytest.param({}, "body -> email", id="missing_email"),
    pytest.param(
        {"email": NEW_EMAIL, "role": "teacher"}, "body -> role", id="extra_field"
    ),
]


class TestSuccessFlow:
    async def test_update_email_as_system_admin_returns_204_and_saves_email(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

        await test_db_session.refresh(target_user)

        assert target_user.email == NEW_EMAIL


class TestEmailRows:
    async def test_update_email_as_system_admin_queues_override_email_to_old_address_only(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        old_email = target_user.email
        admin_headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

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


class TestSessionInvalidation:
    async def test_update_email_with_target_old_access_token_returns_401(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)
        old_target_headers = await make_auth_header(test_db_session, target_user)

        response_before_update = await integration_client.get(
            "/users/me", headers=old_target_headers
        )

        assert response_before_update.status_code == status.HTTP_200_OK

        update_response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert update_response.status_code == status.HTTP_204_NO_CONTENT

        response_after_update = await integration_client.get(
            "/users/me", headers=old_target_headers
        )

        assert response_after_update.status_code == status.HTTP_401_UNAUTHORIZED
        assert (
            response_after_update.json()["error_code"]
            == InvalidAccessTokenError.error_code
        )


class TestCacheHandling:
    async def test_update_email_with_redis_client_deletes_user_cache_keys(
        self,
        test_db_session: AsyncSession,
        test_redis_client: Redis,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)
        cache_keys = (
            UsersCacheKeys.student_detailed_response_key_admin(target_user.id),
            UsersCacheKeys.staff_detailed_response_key_admin(target_user.id),
            UsersCacheKeys.detailed_response_key_self(target_user.id),
        )

        for cache_key in cache_keys:
            await test_redis_client.set(cache_key, "cached-response")

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
        assert await test_redis_client.exists(*cache_keys) == 0


class TestAuth:
    async def test_update_email_without_access_token_returns_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.patch(
            f"/admin/users/{UNKNOWN_USER_ID}/email",
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

    @pytest.mark.parametrize(
        "caller_role",
        NON_ADMIN_ROLES,
        ids=[role.name.lower() for role in NON_ADMIN_ROLES],
    )
    async def test_update_email_as_non_admin_returns_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        caller_role: UserRole,
    ) -> None:
        caller = await make_user(test_db_session, role=caller_role)
        caller_headers = await make_auth_header(test_db_session, caller)

        response = await integration_client.patch(
            f"/admin/users/{UNKNOWN_USER_ID}/email",
            headers=caller_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code


class TestDBConstraintsHandling:
    @pytest.mark.parametrize(
        ["existing_role", "target_role"], EXISTING_AND_TARGET_ROLE_PAIRS
    )
    async def test_update_email_with_taken_email_returns_409(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        existing_role: UserRole,
        target_role: UserRole,
    ) -> None:
        existing_user = await make_user(test_db_session, role=existing_role)
        target_user = await make_user(test_db_session, role=target_role)
        admin_headers = await make_auth_header(test_db_session, system_admin)

        await test_db_session.commit()

        original_email = target_user.email

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": existing_user.email},
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == EmailAlreadyTakenError.error_code

        await test_db_session.refresh(target_user)

        assert target_user.email == original_email


class TestFailureHandling:
    async def test_update_email_without_redis_returns_204_and_saves_email(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        no_redis: None,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT

        await test_db_session.refresh(target_user)

        assert target_user.email == NEW_EMAIL


class TestEligibleUsers:
    async def test_update_email_for_system_admin_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        admin_headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{other_admin.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code

    async def test_update_email_for_unknown_user_returns_404(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        admin_headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{UNKNOWN_USER_ID}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_404_NOT_FOUND
        assert response.json()["error_code"] == UserNotFoundError.error_code


class TestPathValidation:
    @pytest.mark.parametrize(
        "user_id",
        [0, 2_147_483_648],
        ids=["below_minimum", "above_int32_maximum"],
    )
    async def test_update_email_with_out_of_range_user_id_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        user_id: int,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.patch(
            f"/admin/users/{user_id}/email",
            headers=headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        response_body = response.json()

        assert response_body["error_code"] == "VALIDATION_ERROR"
        assert response_body["detail"] == "Request validation failed"
        assert response_body["errors"][0]["field"] == "path -> user_id"


class TestBodyValidation:
    @pytest.mark.parametrize(["request_body", "error_field"], INVALID_BODIES)
    async def test_update_email_with_invalid_body_returns_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        request_body: dict[str, str],
        error_field: str,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)
        original_email = target_user.email

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json=request_body,
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT

        response_body = response.json()

        assert response_body["error_code"] == "VALIDATION_ERROR"
        assert response_body["errors"][0]["field"] == error_field

        await test_db_session.refresh(target_user)

        assert target_user.email == original_email


class TestRateLimiting:
    async def test_update_email_over_rate_limit_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)

        for _ in range(RATE_LIMIT_PER_MINUTE):
            allowed_response = await integration_client.patch(
                f"/admin/users/{target_user.id}/email",
                headers=admin_headers,
                json={"email": NEW_EMAIL},
            )

            assert allowed_response.status_code == status.HTTP_204_NO_CONTENT

        limited_response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == "RATE_LIMIT_EXCEEDED"
        assert "Retry-After" in limited_response.headers

    async def test_update_email_after_another_admin_hits_limit_returns_204(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        other_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        target_user = await make_user(test_db_session, role=UserRole.TEACHER)
        admin_headers = await make_auth_header(test_db_session, system_admin)
        other_admin_headers = await make_auth_header(test_db_session, other_admin)

        for _ in range(RATE_LIMIT_PER_MINUTE + 1):
            exhausting_response = await integration_client.patch(
                f"/admin/users/{target_user.id}/email",
                headers=admin_headers,
                json={"email": NEW_EMAIL},
            )

        assert exhausting_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS

        response = await integration_client.patch(
            f"/admin/users/{target_user.id}/email",
            headers=other_admin_headers,
            json={"email": NEW_EMAIL},
        )

        assert response.status_code == status.HTTP_204_NO_CONTENT
