import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.pagination.schemas import PaginatedResponse
from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.models.user import User
from school_management_system_lite.users.schemas.director import UserFiltersDirector
from school_management_system_lite.users.services import director as user_service
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user


async def _list_students(
    db_session: AsyncSession,
    *,
    skip: int = 0,
    limit: int = 10,
) -> PaginatedResponse[User]:
    return await user_service.list_students(
        db_session,
        skip=skip,
        limit=limit,
        filters=UserFiltersDirector(),
        sort_by=UserSortField.CREATED_AT,
        order=OrderBy.DESC,
    )


class TestSuccessFlow:
    async def test_list_students_returns_paginated_response_with_students(
        self, test_db_session: AsyncSession
    ) -> None:
        student_one = await make_user(test_db_session, role=UserRole.STUDENT)
        student_two = await make_user(test_db_session, role=UserRole.STUDENT)

        response = await _list_students(test_db_session)

        assert {item.id for item in response.items} == {student_one.id, student_two.id}
        assert response.total == 2
        assert response.skip == 0
        assert response.limit == 10
        assert response.has_more is False


class TestHasMoreCalculation:
    @pytest.mark.parametrize(
        ("skip", "limit", "expected_item_count", "expected_has_more"),
        [
            pytest.param(0, 2, 2, True, id="limit_below_total"),
            pytest.param(0, 3, 3, False, id="limit_equals_total"),
            pytest.param(0, 10, 3, False, id="limit_above_total"),
            pytest.param(1, 1, 1, True, id="skip_plus_limit_below_total"),
            pytest.param(2, 1, 1, False, id="skip_plus_limit_equals_total"),
            pytest.param(5, 1, 0, False, id="skip_beyond_total"),
        ],
    )
    async def test_list_students_slices_items_and_sets_has_more_from_skip_limit_and_total(
        self,
        test_db_session: AsyncSession,
        skip: int,
        limit: int,
        expected_item_count: int,
        expected_has_more: bool,
    ) -> None:
        for _ in range(3):
            await make_user(test_db_session, role=UserRole.STUDENT)

        response = await _list_students(test_db_session, skip=skip, limit=limit)

        assert len(response.items) == expected_item_count
        assert response.total == 3
        assert response.has_more is expected_has_more


class TestRolesScope:
    async def test_list_students_excludes_system_admins_directors_and_teachers(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        response = await _list_students(test_db_session)

        assert {item.id for item in response.items} == {student.id}
        assert response.total == 1

    async def test_list_students_includes_students_of_every_status(
        self, test_db_session: AsyncSession
    ) -> None:
        students_by_status = {
            student_status: await make_user(
                test_db_session, role=UserRole.STUDENT, status=student_status
            )
            for student_status in UserStatus
        }

        response = await _list_students(test_db_session)

        assert {item.id for item in response.items} == {
            student.id for student in students_by_status.values()
        }
        assert response.total == len(UserStatus)
