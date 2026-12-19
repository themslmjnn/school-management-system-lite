import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from school_management_system_lite.core.utils.enums import OrderBy
from school_management_system_lite.users.schemas.system_admin import UserFiltersAdmin
from school_management_system_lite.users.services import (
    system_admin as user_admin_service,
)
from school_management_system_lite.users.utils.enums import (
    UserRole,
    UserSortField,
    UserStatus,
)
from tests.factories import make_user


class TestSuccess:
    async def test_list_students_returns_paginated_response_with_students(
        self, test_db_session: AsyncSession
    ) -> None:
        await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        await make_user(test_db_session, role=UserRole.DIRECTOR)
        await make_user(test_db_session, role=UserRole.TEACHER)
        student_one = await make_user(test_db_session, role=UserRole.STUDENT)
        student_two = await make_user(test_db_session, role=UserRole.STUDENT)

        response = await user_admin_service.list_students(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert {item.id for item in response.items} == {student_one.id, student_two.id}
        assert response.total == 2
        assert response.skip == 0
        assert response.limit == 10
        assert response.has_more is False


class TestHasMore:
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
    async def test_list_students_sets_has_more_from_skip_limit_and_total(
        self,
        test_db_session: AsyncSession,
        skip: int,
        limit: int,
        expected_has_more: bool,
    ) -> None:
        for _ in range(3):
            await make_user(test_db_session, role=UserRole.STUDENT)

        response = await user_admin_service.list_students(
            test_db_session,
            skip=skip,
            limit=limit,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert response.total == 3
        assert response.has_more is expected_has_more


class TestRolesScope:
    async def test_list_students_excludes_system_admins_directors_and_teachers(
        self, test_db_session: AsyncSession
    ) -> None:
        system_admin = await make_user(test_db_session, role=UserRole.SYSTEM_ADMIN)
        director = await make_user(test_db_session, role=UserRole.DIRECTOR)
        teacher = await make_user(test_db_session, role=UserRole.TEACHER)
        student = await make_user(test_db_session, role=UserRole.STUDENT)

        response = await user_admin_service.list_students(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        ids = {item.id for item in response.items}

        assert ids == {student.id}
        assert system_admin.id not in ids
        assert director.id not in ids
        assert teacher.id not in ids

    async def test_list_students_includes_students_of_every_status(
        self, test_db_session: AsyncSession
    ) -> None:
        students_by_status = {
            student_status: await make_user(
                test_db_session, role=UserRole.STUDENT, status=student_status
            )
            for student_status in UserStatus
        }

        response = await user_admin_service.list_students(
            test_db_session,
            skip=0,
            limit=10,
            filters=UserFiltersAdmin(),
            sort_by=UserSortField.CREATED_AT,
            order=OrderBy.DESC,
        )

        assert {item.id for item in response.items} == {
            student.id for student in students_by_status.values()
        }
        assert response.total == len(UserStatus)
