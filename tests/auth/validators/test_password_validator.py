import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.auth.utils.constants import (
    PASSWORD_MAX_BYTES,
    PASSWORD_MIN_LENGTH,
)
from school_management_system_lite.auth.utils.validators import validate_password

VALID_PREFIX = "Aa1!"
LENGTH_ERROR = "invalid_password_length"

ACCEPTED_PASSWORDS = [
    pytest.param("Abcdefg1!", id="all-requirements-met"),
    pytest.param("ABCDEFG1!", id="no-lowercase"),
    pytest.param("Abc defg1", id="space-as-special"),
    pytest.param("  Abcdefg1  ", id="surrounding-spaces-kept"),
    pytest.param("Abcdefg1~", id="tilde-as-special"),
    pytest.param("Abcdefg1é", id="non-english-letter-as-special"),
    pytest.param("Abcdefg1😀", id="emoji-as-special"),
]

LENGTH_LIMIT_PASSWORDS = [
    pytest.param(
        VALID_PREFIX + "a" * (PASSWORD_MIN_LENGTH - len(VALID_PREFIX)),
        id="min-length",
    ),
    pytest.param(
        VALID_PREFIX + "a" * (PASSWORD_MAX_BYTES - len(VALID_PREFIX)),
        id="max-bytes",
    ),
]

INVALID_LENGTH_PASSWORDS = [
    pytest.param(
        VALID_PREFIX + "a" * (PASSWORD_MIN_LENGTH - len(VALID_PREFIX) - 1),
        id="below-min-length",
    ),
    pytest.param(
        VALID_PREFIX + "a" * (PASSWORD_MAX_BYTES - len(VALID_PREFIX) + 1),
        id="one-byte-over-ascii",
    ),
    pytest.param(
        "Aa1" + "é" * (PASSWORD_MAX_BYTES // 2),
        id="multibyte-within-char-count",
    ),
]

MISSING_REQUIREMENT_PASSWORDS = [
    pytest.param("abcdefg1!", "password_no_uppercase", id="no-uppercase"),
    pytest.param(
        "Äbcdefg1!",
        "password_no_uppercase",
        id="non-english-uppercase-latin-only",
    ),
    pytest.param(
        "Жbcdefg1!",
        "password_no_uppercase",
        id="non-english-uppercase-cyrillic-only",
    ),
    pytest.param("Abcdefgh!", "password_no_digit", id="no-digit"),
    pytest.param("Abcdefg²!", "password_no_digit", id="superscript-digit-only"),
    pytest.param("Abcdefg٣!", "password_no_digit", id="arabic-indic-digit-only"),
    pytest.param(
        "Abcdefg12",
        "password_no_special_character",
        id="no-special-character",
    ),
]

SEVERAL_FAILURES_PASSWORDS = [
    pytest.param("", LENGTH_ERROR, id="empty-string"),
    pytest.param("abc", LENGTH_ERROR, id="too-short-and-missing-requirements"),
    pytest.param(
        "a" * (PASSWORD_MAX_BYTES + 1),
        LENGTH_ERROR,
        id="too-long-and-missing-requirements",
    ),
    pytest.param(
        "abcdefg!",
        "password_no_uppercase",
        id="no-uppercase-and-no-digit",
    ),
    pytest.param(
        "Abcdefgh",
        "password_no_digit",
        id="no-digit-and-no-special-character",
    ),
]


class TestAcceptedPasswords:
    @pytest.mark.parametrize("password", ACCEPTED_PASSWORDS)
    def test_validate_password_meeting_all_rules_returns_password_unchanged(
        self, password: str
    ) -> None:
        assert validate_password(password) == password


class TestLengthLimits:
    @pytest.mark.parametrize("password", LENGTH_LIMIT_PASSWORDS)
    def test_validate_password_length_at_limit_returns_password_unchanged(
        self, password: str
    ) -> None:
        assert validate_password(password) == password

    @pytest.mark.parametrize("password", INVALID_LENGTH_PASSWORDS)
    def test_validate_password_length_out_of_range_raises_length_error(
        self, password: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_password(password)

        assert error_info.value.type == LENGTH_ERROR


class TestMissingRequirement:
    @pytest.mark.parametrize(
        ("password", "expected_error_type"), MISSING_REQUIREMENT_PASSWORDS
    )
    def test_validate_password_missing_requirement_raises_matching_error(
        self, password: str, expected_error_type: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_password(password)

        assert error_info.value.type == expected_error_type


class TestCheckOrder:
    @pytest.mark.parametrize(
        ("password", "expected_error_type"), SEVERAL_FAILURES_PASSWORDS
    )
    def test_validate_password_failing_several_rules_raises_first_failing_rule(
        self, password: str, expected_error_type: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_password(password)

        assert error_info.value.type == expected_error_type
