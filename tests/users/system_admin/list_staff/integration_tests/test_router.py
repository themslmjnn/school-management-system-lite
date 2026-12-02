from typing import Any

import pytest
from fastapi import status
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.utils.enums import UserRole
from tests.factories import make_user
from tests.helpers import make_auth_header

STAFF_URL = "/admin/users/staff"


class TestSuccess:
    async def test_list_staff_returns_paginated_response(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "created_at", "order": "desc", "skip": 0, "limit": 10},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [teacher.id]
        assert response_data["total"] == 1
        assert response_data["skip"] == 0
        assert response_data["limit"] == 10
        assert response_data["has_more"] is False

    async def test_list_staff_returns_only_list_fields(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == [
            {
                "id": director.id,
                "first_name": director.first_name,
                "last_name": director.last_name,
                "middle_name": director.middle_name,
                "role": director.role,
                "status": director.status,
            }
        ]

    async def test_list_staff_without_query_params_uses_default_pagination(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["skip"] == 0
        assert response.json()["limit"] == 10

    async def test_list_staff_when_no_staff_exist_returns_empty_page(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["items"] == []
        assert response.json()["total"] == 0
        assert response.json()["has_more"] is False


class TestQueryWiring:
    @pytest.mark.parametrize(
        ("filter_field", "matching_value", "non_matching_value", "filter_value"),
        [
            pytest.param("first_name", "Umarali", "Shavkat", "umar", id="first_name"),
            pytest.param("last_name", "Mirzoev", "Misokov", "mirzo", id="last_name"),
            pytest.param(
                "phone_number",
                "+992111111111",
                "+992222222222",
                "111",
                id="phone_number",
            ),
            pytest.param(
                "email", "umar@gmail.com", "shavkat@gmail.com", "umar", id="email"
            ),
        ],
    )
    async def test_list_staff_with_filter_returns_only_matching_staff(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
        matching_value: str,
        non_matching_value: str,
        filter_value: str,
    ) -> None:
        matching_fields: dict[str, Any] = {filter_field: matching_value}
        non_matching_fields: dict[str, Any] = {filter_field: non_matching_value}
        
        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, **matching_fields
        )
        await make_user(
            test_db_session, role=UserRole.TEACHER, **non_matching_fields
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: filter_value}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["total"] == 1
        assert [item["id"] for item in response.json()["items"]] == [
            matching_teacher.id
        ]

    async def test_list_staff_with_padded_filter_matches_trimmed_value(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        matching_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Umar"
        )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={"first_name": " umar "}, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK
        assert [item["id"] for item in response.json()["items"]] == [
            matching_teacher.id
        ]

    async def test_list_staff_with_skip_and_limit_returns_requested_slice(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
    ) -> None:
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Aziz")
        middle_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, first_name="Behruz"
        )
        await make_user(test_db_session, role=UserRole.TEACHER, first_name="Shavkat")
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "first_name", "order": "asc", "skip": 1, "limit": 1},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK

        response_data = response.json()

        assert [item["id"] for item in response_data["items"]] == [middle_teacher.id]
        assert response_data["total"] == 3
        assert response_data["skip"] == 1
        assert response_data["limit"] == 1
        assert response_data["has_more"] is True

    @pytest.mark.parametrize(
        ("order", "expected_first_names"),
        [
            pytest.param("asc", ["Aziz", "Behruz", "Shavkat"], id="asc"),
            pytest.param("desc", ["Shavkat", "Behruz", "Aziz"], id="desc"),
        ],
    )
    async def test_list_staff_with_sort_params_returns_requested_order(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        order: str,
        expected_first_names: list[str],
    ) -> None:
        for first_name in ("Shavkat", "Aziz", "Behruz"):
            await make_user(
                test_db_session, role=UserRole.TEACHER, first_name=first_name
            )
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL,
            params={"sort_by": "first_name", "order": order},
            headers=headers,
        )

        assert response.status_code == status.HTTP_200_OK
        assert [
            item["first_name"] for item in response.json()["items"]
        ] == expected_first_names


class TestValidation:
    @pytest.mark.parametrize(
        "filter_field",
        ["first_name", "last_name", "phone_number", "email"],
    )
    async def test_list_staff_with_whitespace_only_filter_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        filter_field: str,
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params={filter_field: "   "}, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({"sort_by": "unknown"}, id="unknown_sort_by"),
            pytest.param({"order": "sideways"}, id="unknown_order"),
            pytest.param({"skip": -1}, id="negative_skip"),
            pytest.param({"skip": 1_001}, id="skip_above_cap"),
            pytest.param({"limit": 0}, id="limit_below_min"),
            pytest.param({"limit": 101}, id="limit_above_max"),
            pytest.param({"first_name": "ab"}, id="first_name_too_short"),
            pytest.param({"first_name": "a" * 11}, id="first_name_too_long"),
            pytest.param({"last_name": "ab"}, id="last_name_too_short"),
            pytest.param({"last_name": "a" * 11}, id="last_name_too_long"),
            pytest.param({"phone_number": "12"}, id="phone_number_too_short"),
            pytest.param({"phone_number": "1" * 11}, id="phone_number_too_long"),
            pytest.param({"email": "ab"}, id="email_too_short"),
            pytest.param({"email": "a" * 16}, id="email_too_long"),
        ],
    )
    async def test_list_staff_with_invalid_query_params_raises_422(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, str | int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT
        assert response.json()["error_code"] == "VALIDATION_ERROR"

    @pytest.mark.parametrize(
        "params",
        [
            pytest.param({"skip": 1_000}, id="skip_at_cap"),
            pytest.param({"limit": 1}, id="limit_at_min"),
            pytest.param({"limit": 100}, id="limit_at_max"),
        ],
    )
    async def test_list_staff_with_boundary_pagination_values_returns_200(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        system_admin: User,
        params: dict[str, int],
    ) -> None:
        headers = await make_auth_header(test_db_session, system_admin)

        response = await integration_client.get(
            STAFF_URL, params=params, headers=headers
        )

        assert response.status_code == status.HTTP_200_OK

        for key, value in params.items():
            assert response.json()[key] == value


class TestAuth:
    async def test_list_staff_without_token_raises_401(
        self, integration_client: AsyncClient
    ) -> None:
        response = await integration_client.get(STAFF_URL)

        assert response.status_code == status.HTTP_401_UNAUTHORIZED

    @pytest.mark.parametrize(
        "role",
        [UserRole.DIRECTOR, UserRole.TEACHER, UserRole.STUDENT],
        ids=["director", "teacher", "student"],
    )
    async def test_list_staff_as_non_admin_raises_403(
        self,
        test_db_session: AsyncSession,
        integration_client: AsyncClient,
        role: UserRole,
    ) -> None:
        user = await make_user(test_db_session, role=role)
        headers = await make_auth_header(test_db_session, user)

        response = await integration_client.get(STAFF_URL, headers=headers)

        assert response.status_code == status.HTTP_403_FORBIDDEN
