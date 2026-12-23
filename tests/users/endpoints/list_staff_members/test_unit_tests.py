import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas import system_admin as user_schemas
from school_management_system_lite.users.services import system_admin as user_service
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user


class TestSuccessFlow:
    async def test_list_staff_members_returns_paginated_response_with_staff(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        await make_user(test_db_session, role=UserRole.STUDENT)

        response = await user_service.list_staff_members(
            test_db_session,
            skip=0,
            limit=10,
            filters=user_schemas.UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert {item.id for item in response.items} == {director.id, teacher.id}
        assert response.total == 2
        assert response.skip == 0
        assert response.limit == 10
        assert response.has_more is False


class TestHasMoreCalculation:
    @pytest.mark.parametrize(
        ("skip", "limit", "expected_has_more"),
        [
            pytest.param(0, 2, True, id="limit_below_total"),
            pytest.param(0, 3, False, id="limit_equals_total"),
            pytest.param(0, 10, False, id="limit_above_total"),
            pytest.param(1, 1, True, id="skip_plus_limit_below_total"),
            pytest.param(2, 1, False, id="skip_plus_limit_equals_total"),
            pytest.param(5, 1, False, id="skip_beyond_total"),
        ],
    )
    async def test_list_staff_members_sets_has_more_from_skip_limit_and_total(
        self,
        test_db_session: AsyncSession,
        skip: int,
        limit: int,
        expected_has_more: bool,
    ) -> None:
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        await make_user(test_db_session, role=UserRole.TEACHER)

        response = await user_service.list_staff_members(
            test_db_session,
            skip=skip,
            limit=limit,
            filters=user_schemas.UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert response.total == 3
        assert response.has_more is expected_has_more


class TestRolesScope:
    async def test_list_staff_members_excludes_system_admins_and_students(
        self, test_db_session: AsyncSession
    ) -> None:
        system_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        response = await user_service.list_staff_members(
            test_db_session,
            skip=0,
            limit=10,
            filters=user_schemas.UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        ids = {item.id for item in response.items}

        assert ids == {director.id, teacher.id}
        assert system_admin.id not in ids
        assert student.id not in ids

    async def test_list_staff_members_includes_staff_of_every_listable_status(
        self, test_db_session: AsyncSession
    ) -> None:
        active_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, status=UserStatus.ACTIVE
        )
        inactive_teacher = await make_user(
            test_db_session, role=UserRole.TEACHER, status=UserStatus.INACTIVE
        )
        pending_director = await make_user(
            test_db_session,
            role=UserRole.DIRECTOR,
            status=UserStatus.PENDING_ACTIVATION,
        )

        response = await user_service.list_staff_members(
            test_db_session,
            skip=0,
            limit=10,
            filters=user_schemas.UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert {item.id for item in response.items} == {
            active_teacher.id,
            inactive_teacher.id,
            pending_director.id,
        }
        assert response.total == 3
