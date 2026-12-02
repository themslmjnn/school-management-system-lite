import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.auth.utils.constants import PASSWORD_MAX_BYTES
from school_management_system_lite.auth.utils.validators import validate_password

VALID_PREFIX = "Aa1!"


class TestAcceptedPasswords:
    @pytest.mark.parametrize(
        "password",
        [
            pytest.param("Abcdefg1!", id="all-requirements-met"),
            pytest.param("Abc defg1", id="space-as-special"),
            pytest.param("Abcdefg1~", id="previously-disallowed-symbol"),
            pytest.param("Abcdefg1é", id="non-english-letter-as-special"),
            pytest.param("Abcdefg1😀", id="emoji-as-special"),
        ],
    )
    def test_validate_password_meeting_all_rules_returns_password_unchanged(
        self, password: str
    ) -> None:
        assert validate_password(password) == password


class TestByteLimit:
    def test_validate_password_at_max_bytes_returns_password_unchanged(self) -> None:
        password = VALID_PREFIX + "a" * (PASSWORD_MAX_BYTES - len(VALID_PREFIX))

        assert len(password.encode()) == PASSWORD_MAX_BYTES
        assert validate_password(password) == password

    @pytest.mark.parametrize(
        "password",
        [
            pytest.param(
                VALID_PREFIX + "a" * (PASSWORD_MAX_BYTES - len(VALID_PREFIX) + 1),
                id="one-byte-over-ascii",
            ),
            pytest.param(
                "Aa1" + "é" * (PASSWORD_MAX_BYTES // 2),
                id="multibyte-within-char-count",
            ),
        ],
    )
    def test_validate_password_over_max_bytes_raises_password_too_long(
        self, password: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            validate_password(password)

        assert exc_info.value.type == "password_too_long"


class TestMissingRequirement:
    @pytest.mark.parametrize(
        ("password", "expected_error_type"),
        [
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
            pytest.param(
                "Abcdefg²!",
                "password_no_digit",
                id="superscript-digit-only",
            ),
            pytest.param(
                "Abcdefg٣!",
                "password_no_digit",
                id="arabic-indic-digit-only",
            ),
            pytest.param(
                "Abcdefg12",
                "password_no_special_character",
                id="no-special-character",
            ),
        ],
    )
    def test_validate_password_missing_requirement_raises_matching_error(
        self, password: str, expected_error_type: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            validate_password(password)

        assert exc_info.value.type == expected_error_type


class TestCheckOrder:
    @pytest.mark.parametrize(
        ("password", "expected_error_type"),
        [
            pytest.param(
                "a" * (PASSWORD_MAX_BYTES + 1),
                "password_too_long",
                id="too-long-and-missing-everything",
            ),
            pytest.param("", "password_no_uppercase", id="empty-string"),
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
        ],
    )
    def test_validate_password_failing_several_rules_raises_first_failing_rule(
        self, password: str, expected_error_type: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as exc_info:
            validate_password(password)

        assert exc_info.value.type == expected_error_type
