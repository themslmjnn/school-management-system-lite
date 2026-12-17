import itertools
from collections.abc import Callable
from typing import NoReturn

import pytest
from fastapi import status
from httpx import AsyncClient, Response
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.auth.models.activation import UserActivation
from school_management_system_lite.auth.utils.exceptions import (
    InvalidAccessTokenError,
)
from school_management_system_lite.core.database.base import Base
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.emails.models import Email
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.repositories import (
    base as user_base_repository,
)
from school_management_system_lite.users.services import (
    system_admin as user_admin_service,
)
from school_management_system_lite.users.utils.enums import UserRole, UserStatus
from school_management_system_lite.users.utils.exceptions import (
    EmailAlreadyTakenError,
    PhoneNumberAlreadyTakenError,
)
from tests.factories import make_create_user_payload, make_user
from tests.helpers import make_auth_header

CREATE_USER_URL = "/admin/users"

VALIDATION_ERROR_CODE = "VALIDATION_ERROR"
INTERNAL_SERVER_ERROR_CODE = "INTERNAL_SERVER_ERROR"

RATE_LIMIT_EXCEEDED_ERROR_CODE = "RATE_LIMIT_EXCEEDED"
RATE_LIMIT_PER_MINUTE = 7

CREATABLE_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)
NON_ADMIN_ROLES = (UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT)

CREATED_MODELS = (User, UserActivation, Email)

REQUIRED_FIELDS = (
    "first_name",
    "last_name",
    "role",
    "phone_number",
    "email",
    "date_of_birth",
)

SERVER_CONTROLLED_FIELD_CASES = [
    pytest.param("status", UserStatus.ACTIVE.value, id="status"),
    pytest.param("created_by", 1, id="created_by"),
]

EXISTING_AND_NEW_ROLE_PAIRS = [
    pytest.param(
        existing_role,
        new_role,
        id=f"{existing_role.name.lower()}_exists-{new_role.name.lower()}_new",
    )
    for existing_role, new_role in itertools.product(CREATABLE_ROLES, repeat=2)
]

FORMATTED_DUPLICATE_CASES = [
    pytest.param(
        "email",
        lambda value: f"  {value.upper()}  ",
        EmailAlreadyTakenError.error_code,
        id="email_uppercase_and_padded",
    ),
    pytest.param(
        "phone_number",
        lambda value: f"{value[:4]} {value[4:7]} {value[7:10]} {value[10:]}",
        PhoneNumberAlreadyTakenError.error_code,
        id="phone_number_with_spaces",
    ),
]


async def _count_rows(test_db_session: AsyncSession, model: type[Base]) -> int:
    return await test_db_session.scalar(select(func.count()).select_from(model)) or 0


async def _post_new_user(client: AsyncClient, headers: dict[str, str]) -> Response:
    payload = make_create_user_payload()

    return await client.post(
        CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
    )


def _raise_unmapped_integrity_error(*args: object, **kwargs: object) -> NoReturn:
    raise IntegrityError("INSERT", {}, Exception("unmapped integrity failure"))


class TestSuccessFlow:
    @pytest.mark.parametrize(
        "role", CREATABLE_ROLES, ids=[role.name.lower() for role in CREATABLE_ROLES]
    )
    async def test_create_user_valid_payload_returns_201_with_user_body(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        role: UserRole,
    ) -> None:
        payload = make_create_user_payload(role=role)

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        assert response.status_code == status.HTTP_201_CREATED

        response_body = response.json()

        assert response_body["id"] is not None

        assert response_body["first_name"] == payload.first_name
        assert response_body["last_name"] == payload.last_name
        assert response_body["middle_name"] == payload.middle_name

        assert response_body["date_of_birth"] == payload.date_of_birth.isoformat()
        assert response_body["address"] == payload.address

        assert response_body["phone_number"] == payload.phone_number
        assert response_body["email"] == payload.email

        assert response_body["role"] == role
        assert response_body["status"] == UserStatus.PENDING_ACTIVATION
        assert response_body["created_at"] is not None

        assert "password_hash" not in response_body

    async def test_create_user_valid_payload_records_calling_admin_as_creator(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        payload = make_create_user_payload()

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        assert response.status_code == status.HTTP_201_CREATED

        created_user = await user_base_repository.get_by_id(
            test_db_session, user_id=response.json()["id"]
        )

        assert created_user is not None
        assert created_user.created_by == system_admin.id

    async def test_create_user_payload_without_optional_fields_returns_201_with_null_values(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        request_body = make_create_user_payload().model_dump(mode="json")

        del request_body["middle_name"]
        del request_body["address"]

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=request_body
        )

        assert response.status_code == status.HTTP_201_CREATED

        response_body = response.json()

        assert response_body["middle_name"] is None
        assert response_body["address"] is None


class TestAuth:
    async def test_create_user_without_access_token_returns_401_and_creates_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        payload = make_create_user_payload()

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, json=payload.model_dump(mode="json")
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

        assert row_counts_after == row_counts_before

    async def test_create_user_malformed_access_token_returns_401_and_creates_nothing(
        self, test_db_session: AsyncSession, integration_client: AsyncClient
    ) -> None:
        payload = make_create_user_payload()

        headers = {"Authorization": "Bearer not-a-valid-token"}

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_401_UNAUTHORIZED
        assert response.json()["error_code"] == InvalidAccessTokenError.error_code

        assert row_counts_after == row_counts_before

    @pytest.mark.parametrize(
        "role", NON_ADMIN_ROLES, ids=[role.name.lower() for role in NON_ADMIN_ROLES]
    )
    async def test_create_user_non_system_admin_role_returns_403_and_creates_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        non_admin_user = await make_user(test_db_session, role=role)

        headers = await make_auth_header(test_db_session, non_admin_user)

        payload = make_create_user_payload()

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert response.json()["error_code"] == AccessDeniedError.error_code

        assert row_counts_after == row_counts_before


class TestDBConstraintsHandling:
    @pytest.mark.parametrize(["existing_role", "new_role"], EXISTING_AND_NEW_ROLE_PAIRS)
    async def test_create_user_duplicate_phone_number_returns_409_with_error_code(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        existing_role: UserRole,
        new_role: UserRole,
    ) -> None:
        existing_user = await make_user(test_db_session, role=existing_role)

        payload = make_create_user_payload(
            role=new_role, phone_number=existing_user.phone_number
        )

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == PhoneNumberAlreadyTakenError.error_code

    @pytest.mark.parametrize(["existing_role", "new_role"], EXISTING_AND_NEW_ROLE_PAIRS)
    async def test_create_user_duplicate_email_returns_409_with_error_code(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        existing_role: UserRole,
        new_role: UserRole,
    ) -> None:
        existing_user = await make_user(test_db_session, role=existing_role)

        payload = make_create_user_payload(role=new_role, email=existing_user.email)

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == EmailAlreadyTakenError.error_code

    @pytest.mark.parametrize(
        ["duplicated_field", "to_formatted_variant", "expected_error_code"],
        FORMATTED_DUPLICATE_CASES,
    )
    async def test_create_user_duplicate_value_with_formatting_difference_returns_409(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        duplicated_field: str,
        to_formatted_variant: Callable[[str], str],
        expected_error_code: str,
    ) -> None:
        existing_user = await make_user(test_db_session)

        request_body = make_create_user_payload().model_dump(mode="json")

        request_body[duplicated_field] = to_formatted_variant(
            getattr(existing_user, duplicated_field)
        )

        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=request_body
        )

        assert response.status_code == status.HTTP_409_CONFLICT
        assert response.json()["error_code"] == expected_error_code


class TestFailureHandling:
    async def test_create_user_unmapped_integrity_error_returns_500_and_persists_nothing(
        self,
        test_db_session: AsyncSession,
        server_error_client: AsyncClient,
        system_admin: User,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setattr(
            user_admin_service, "generate_token", _raise_unmapped_integrity_error
        )

        payload = make_create_user_payload()

        headers = await make_auth_header(test_db_session, system_admin)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await server_error_client.post(
            CREATE_USER_URL, headers=headers, json=payload.model_dump(mode="json")
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        assert response.status_code == status.HTTP_500_INTERNAL_SERVER_ERROR
        assert response.json() == {
            "error_code": INTERNAL_SERVER_ERROR_CODE,
            "detail": "Internal server error",
        }

        assert row_counts_after == row_counts_before


class TestRoleRestrictions:
    async def test_create_user_payload_system_admin_role_returns_422_and_creates_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        request_body = make_create_user_payload().model_dump(mode="json")
        request_body["role"] = UserRole.SYSTEM_ADMIN.value

        headers = await make_auth_header(test_db_session, system_admin)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=request_body
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

        assert "body -> role" in error_fields

        assert row_counts_after == row_counts_before


class TestRequiredFields:
    @pytest.mark.parametrize("missing_field", REQUIRED_FIELDS, ids=REQUIRED_FIELDS)
    async def test_create_user_missing_required_field_returns_422_and_creates_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        missing_field: str,
    ) -> None:
        request_body = make_create_user_payload().model_dump(mode="json")

        del request_body[missing_field]

        headers = await make_auth_header(test_db_session, system_admin)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=request_body
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

        assert f"body -> {missing_field}" in error_fields

        assert row_counts_after == row_counts_before


class TestForbiddenFields:
    @pytest.mark.parametrize(
        ["extra_field", "extra_value"], SERVER_CONTROLLED_FIELD_CASES
    )
    async def test_create_user_payload_with_server_controlled_field_returns_422_and_creates_nothing(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        extra_field: str,
        extra_value: str | int,
    ) -> None:
        request_body = make_create_user_payload().model_dump(mode="json")
        request_body[extra_field] = extra_value

        headers = await make_auth_header(test_db_session, system_admin)

        row_counts_before = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        response = await integration_client.post(
            CREATE_USER_URL, headers=headers, json=request_body
        )

        row_counts_after = [
            await _count_rows(test_db_session, model) for model in CREATED_MODELS
        ]

        error_fields = [error["field"] for error in response.json()["errors"]]

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == VALIDATION_ERROR_CODE

        assert f"body -> {extra_field}" in error_fields

        assert row_counts_after == row_counts_before


class TestRateLimiting:
    async def test_create_user_eighth_request_within_minute_returns_429(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        limiter_on: None,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        allowed_statuses = [
            (await _post_new_user(integration_client, headers)).status_code
            for _ in range(RATE_LIMIT_PER_MINUTE)
        ]

        limited_response = await _post_new_user(integration_client, headers)

        assert allowed_statuses == [status.HTTP_201_CREATED] * RATE_LIMIT_PER_MINUTE
        assert limited_response.status_code == status.HTTP_429_TOO_MANY_REQUESTS
        assert limited_response.json()["error_code"] == RATE_LIMIT_EXCEEDED_ERROR_CODE
