from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta, tzinfo

import pytest
from pydantic import ValidationError
from pydantic_core import PydanticCustomError

from school_management_system_lite.users.schemas.system_admin import CreateUserAdmin
from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils import helpers, validators
from school_management_system_lite.users.utils.enums import UserRole
from school_management_system_lite.users.utils.helpers import calculate_age
from school_management_system_lite.users.utils.validators import (
    validate_date_of_birth_non_student,
    validate_date_of_birth_student,
)

DateOfBirthValidator = Callable[..., date]

TODAY = date(2026, 3, 10)
ONE_DAY = timedelta(days=1)

NOT_IN_PAST = "date_of_birth_not_in_past"
TOO_YOUNG = "date_of_birth_too_young"
TOO_OLD = "date_of_birth_too_old"


def _birthday_today(age: int) -> date:
    """A birth date whose owner turns `age` on TODAY."""

    return date(TODAY.year - age, TODAY.month, TODAY.day)


def _years_ago(years: int) -> date:
    """A birth date about `years` before the current UTC date (day capped at 28)."""

    today = datetime.now(UTC).date()

    return date(today.year - years, today.month, min(today.day, 28))


class _FrozenDatetime(datetime):
    """Clock fixed at 23:30 UTC on TODAY, when clocks east of UTC show the next day."""

    @classmethod
    def now(cls, tz: tzinfo | None = None) -> datetime:
        instant = datetime(TODAY.year, TODAY.month, TODAY.day, 23, 30, tzinfo=UTC)

        if tz is None:
            # simulates a machine running on UTC+5
            return (instant + timedelta(hours=5)).replace(tzinfo=None)

        return instant.astimezone(tz)


@pytest.fixture
def frozen_clock(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(validators, "datetime", _FrozenDatetime)
    monkeypatch.setattr(helpers, "datetime", _FrozenDatetime)


VALIDATORS = [
    pytest.param(validate_date_of_birth_student, id="student"),
    pytest.param(validate_date_of_birth_non_student, id="non-student"),
]

MIN_AGE_RULES = [
    pytest.param(
        validate_date_of_birth_student, user_constants.STUDENT_MIN_AGE, id="student"
    ),
    pytest.param(
        validate_date_of_birth_non_student,
        user_constants.NON_STUDENT_MIN_AGE,
        id="non-student",
    ),
]

MAX_AGE_RULES = [
    pytest.param(
        validate_date_of_birth_student, user_constants.STUDENT_MAX_AGE, id="student"
    ),
    pytest.param(
        validate_date_of_birth_non_student,
        user_constants.NON_STUDENT_MAX_AGE,
        id="non-student",
    ),
]

REJECTED_DATES = [
    pytest.param(TODAY + ONE_DAY, NOT_IN_PAST, id="tomorrow"),
    pytest.param(TODAY, NOT_IN_PAST, id="today"),
    pytest.param(TODAY - ONE_DAY, TOO_YOUNG, id="yesterday"),
    pytest.param(date(1900, 1, 1), TOO_OLD, id="year-1900"),
]

ERROR_MESSAGES = [
    pytest.param(
        validate_date_of_birth_student,
        _birthday_today(user_constants.STUDENT_MIN_AGE) + ONE_DAY,
        f"Student must be at least {user_constants.STUDENT_MIN_AGE} years old",
        id="student-too-young",
    ),
    pytest.param(
        validate_date_of_birth_student,
        _birthday_today(user_constants.STUDENT_MAX_AGE + 1),
        f"Student must be {user_constants.STUDENT_MAX_AGE} years old or younger",
        id="student-too-old",
    ),
    pytest.param(
        validate_date_of_birth_student,
        TODAY,
        "Date of birth must be in the past",
        id="not-in-past",
    ),
    pytest.param(
        validate_date_of_birth_non_student,
        _birthday_today(user_constants.NON_STUDENT_MIN_AGE) + ONE_DAY,
        f"Staff must be at least {user_constants.NON_STUDENT_MIN_AGE} years old",
        id="staff-too-young",
    ),
    pytest.param(
        validate_date_of_birth_non_student,
        _birthday_today(user_constants.NON_STUDENT_MAX_AGE + 1),
        f"Staff must be {user_constants.NON_STUDENT_MAX_AGE} years old or younger",
        id="staff-too-old",
    ),
]

AGE_CASES = [
    pytest.param(date(2000, 3, 10), TODAY, 26, id="birthday-today"),
    pytest.param(date(2000, 3, 11), TODAY, 25, id="birthday-tomorrow"),
    pytest.param(date(2000, 3, 9), TODAY, 26, id="birthday-yesterday"),
    pytest.param(date(2000, 2, 20), TODAY, 26, id="month-passed-day-larger"),
    pytest.param(date(2000, 4, 5), TODAY, 25, id="month-not-reached-day-smaller"),
    pytest.param(TODAY, TODAY, 0, id="born-today"),
    pytest.param(date(2004, 2, 29), date(2026, 2, 28), 21, id="leap-day-feb-28"),
    pytest.param(date(2004, 2, 29), date(2026, 3, 1), 22, id="leap-day-march-1"),
    pytest.param(date(2020, 2, 29), date(2026, 2, 28), 5, id="leap-day-child-feb-28"),
    pytest.param(date(2020, 2, 29), date(2026, 3, 1), 6, id="leap-day-child-march-1"),
]

BASE_PAYLOAD = {
    "first_name": "Umar",
    "last_name": "Ali",
    "phone_number": "+998901234567",
    "email": "umar.ali@school.com",
}


class TestDateOfBirthAccepted:
    @pytest.mark.parametrize(("validator", "min_age"), MIN_AGE_RULES)
    def test_validate_date_of_birth_youngest_allowed_age_returns_date(
        self, validator: DateOfBirthValidator, min_age: int
    ) -> None:
        birth_date = _birthday_today(min_age)

        assert validator(birth_date, today=TODAY) == birth_date

    @pytest.mark.parametrize(("validator", "max_age"), MAX_AGE_RULES)
    def test_validate_date_of_birth_oldest_allowed_age_returns_date(
        self, validator: DateOfBirthValidator, max_age: int
    ) -> None:
        # turns max_age + 1 tomorrow
        birth_date = _birthday_today(max_age + 1) + ONE_DAY

        assert validator(birth_date, today=TODAY) == birth_date


class TestDateOfBirthRejected:
    @pytest.mark.parametrize(("validator", "min_age"), MIN_AGE_RULES)
    def test_validate_date_of_birth_one_day_below_min_age_raises_too_young(
        self, validator: DateOfBirthValidator, min_age: int
    ) -> None:
        birth_date = _birthday_today(min_age) + ONE_DAY

        with pytest.raises(PydanticCustomError) as error_info:
            validator(birth_date, today=TODAY)

        assert error_info.value.type == TOO_YOUNG

    @pytest.mark.parametrize(("validator", "max_age"), MAX_AGE_RULES)
    def test_validate_date_of_birth_above_max_age_raises_too_old(
        self, validator: DateOfBirthValidator, max_age: int
    ) -> None:
        birth_date = _birthday_today(max_age + 1)

        with pytest.raises(PydanticCustomError) as error_info:
            validator(birth_date, today=TODAY)

        assert error_info.value.type == TOO_OLD

    @pytest.mark.parametrize("validator", VALIDATORS)
    @pytest.mark.parametrize(("birth_date", "error_type"), REJECTED_DATES)
    def test_validate_date_of_birth_invalid_date_raises_matching_error(
        self, validator: DateOfBirthValidator, birth_date: date, error_type: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validator(birth_date, today=TODAY)

        assert error_info.value.type == error_type

    @pytest.mark.parametrize(
        ("validator", "birth_date", "expected_message"), ERROR_MESSAGES
    )
    def test_validate_date_of_birth_invalid_date_raises_readable_message(
        self,
        validator: DateOfBirthValidator,
        birth_date: date,
        expected_message: str,
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validator(birth_date, today=TODAY)

        assert error_info.value.message() == expected_message


@pytest.mark.usefixtures("frozen_clock")
class TestDateOfBirthDefaultToday:
    @pytest.mark.parametrize(("validator", "min_age"), MIN_AGE_RULES)
    def test_validate_date_of_birth_min_age_reached_on_utc_today_returns_date(
        self, validator: DateOfBirthValidator, min_age: int
    ) -> None:
        birth_date = _birthday_today(min_age)

        assert validator(birth_date) == birth_date

    @pytest.mark.parametrize(("validator", "min_age"), MIN_AGE_RULES)
    def test_validate_date_of_birth_min_age_reached_after_utc_today_raises_too_young(
        self, validator: DateOfBirthValidator, min_age: int
    ) -> None:
        birth_date = _birthday_today(min_age) + ONE_DAY

        with pytest.raises(PydanticCustomError) as error_info:
            validator(birth_date)

        assert error_info.value.type == TOO_YOUNG


class TestCalculateAge:
    @pytest.mark.parametrize(("birth_date", "today", "expected_age"), AGE_CASES)
    def test_calculate_age_given_today_returns_completed_years(
        self, birth_date: date, today: date, expected_age: int
    ) -> None:
        assert calculate_age(birth_date, today) == expected_age

    @pytest.mark.usefixtures("frozen_clock")
    @pytest.mark.parametrize(
        ("birth_date", "expected_age"),
        [
            pytest.param(date(2000, 3, 10), 26, id="birthday-utc-today"),
            pytest.param(date(2000, 3, 11), 25, id="birthday-utc-tomorrow"),
        ],
    )
    def test_calculate_age_without_today_uses_utc_date(
        self, birth_date: date, expected_age: int
    ) -> None:
        assert calculate_age(birth_date) == expected_age


class TestCreateUserAdminDateOfBirth:
    @pytest.mark.parametrize(
        ("role", "age"),
        [
            pytest.param(UserRole.STUDENT, 10, id="student"),
            pytest.param(UserRole.TEACHER, 30, id="teacher"),
            pytest.param(UserRole.DIRECTOR, 45, id="director"),
        ],
    )
    def test_create_user_valid_age_for_role_keeps_date_of_birth(
        self, role: UserRole, age: int
    ) -> None:
        birth_date = _years_ago(age)

        payload = CreateUserAdmin.model_validate(
            {**BASE_PAYLOAD, "role": role, "date_of_birth": birth_date}
        )

        assert payload.date_of_birth == birth_date

    @pytest.mark.parametrize(
        ("role", "age", "error_type"),
        [
            pytest.param(UserRole.STUDENT, 3, TOO_YOUNG, id="student-too-young"),
            pytest.param(UserRole.STUDENT, 40, TOO_OLD, id="student-too-old"),
            pytest.param(UserRole.TEACHER, 10, TOO_YOUNG, id="teacher-too-young"),
            pytest.param(UserRole.DIRECTOR, 90, TOO_OLD, id="director-too-old"),
        ],
    )
    def test_create_user_invalid_age_for_role_reports_date_of_birth_error(
        self, role: UserRole, age: int, error_type: str
    ) -> None:
        with pytest.raises(ValidationError) as error_info:
            CreateUserAdmin.model_validate(
                {**BASE_PAYLOAD, "role": role, "date_of_birth": _years_ago(age)}
            )

        errors = error_info.value.errors()

        assert [(error["loc"], error["type"]) for error in errors] == [
            (("date_of_birth",), error_type)
        ]

    def test_create_user_invalid_role_reports_only_role_error(self) -> None:
        with pytest.raises(ValidationError) as error_info:
            CreateUserAdmin.model_validate(
                {**BASE_PAYLOAD, "role": "parent", "date_of_birth": _years_ago(30)}
            )

        assert [error["loc"] for error in error_info.value.errors()] == [("role",)]
