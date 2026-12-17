from collections.abc import Callable

import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils.validators import (
    validate_first_name,
    validate_last_name,
    validate_middle_name,
    validate_name,
)

NameValidator = Callable[[str], str | None]

REQUIRED_FIELD_VALIDATORS = [
    pytest.param(validate_first_name, "first_name", id="first-name"),
    pytest.param(validate_last_name, "last_name", id="last-name"),
]

FIELD_VALIDATORS = [
    *REQUIRED_FIELD_VALIDATORS,
    pytest.param(validate_middle_name, "middle_name", id="middle-name"),
]

NAME_VALIDATORS = [
    pytest.param(validate_first_name, id="first-name"),
    pytest.param(validate_last_name, id="last-name"),
    pytest.param(validate_middle_name, id="middle-name"),
]

BLANK_NAMES = [
    pytest.param("", id="empty"),
    pytest.param("   ", id="spaces-only"),
    pytest.param("\t\n", id="tab-and-newline"),
]

CAPITALIZATION_NAMES = [
    pytest.param("Umarali", "Umarali", id="already-formatted"),
    pytest.param("UMARALI", "Umarali", id="all-uppercase"),
    pytest.param("umarali", "Umarali", id="all-lowercase"),
    pytest.param("UmarAli", "Umarali", id="inner-uppercase"),
]

WHITESPACE_NAMES = [
    pytest.param("Umar Ali", "Umar Ali", id="two-words"),
    pytest.param("Umar Ali Name", "Umar Ali Name", id="three-words"),
    pytest.param("  Umar   Ali  ", "Umar Ali", id="extra-spaces"),
    pytest.param("Umar\tAli", "Umar Ali", id="tab-between-words"),
    pytest.param("Umar\nAli", "Umar Ali", id="newline-between-words"),
]

MARKED_NAMES = [
    pytest.param("Umar-Ali", "Umar-Ali", id="hyphen"),
    pytest.param("umar-ali", "Umar-Ali", id="hyphen-lowercase"),
    pytest.param("Umar'Ali", "Umar'Ali", id="apostrophe"),
    pytest.param("o'brian", "O'Brian", id="one-letter-before-apostrophe"),
    pytest.param("U'mar", "U'Mar", id="apostrophe-after-first-letter"),
    pytest.param("al-b", "Al-B", id="one-letter-after-hyphen"),
    pytest.param("Um-m", "Um-M", id="hyphen-before-last-letter"),
    pytest.param("A-B", "A-B", id="one-letter-both-sides-of-hyphen"),
    pytest.param("O'B", "O'B", id="one-letter-both-sides-of-apostrophe"),
    pytest.param(
        "Umar-Ali Smith-Jones", "Umar-Ali Smith-Jones", id="hyphen-in-two-words"
    ),
    pytest.param("a'b c-d e-f", "A'B C-D E-F", id="mark-in-each-of-three-words"),
]

ACCEPTED_NAMES = [*CAPITALIZATION_NAMES, *WHITESPACE_NAMES, *MARKED_NAMES]

LENGTH_BOUNDARY_NAMES = [
    pytest.param("Um", "Um", id="min-length"),
    pytest.param(
        "a" * user_constants.NAME_MAX_LENGTH,
        "A" + "a" * (user_constants.NAME_MAX_LENGTH - 1),
        id="max-length",
    ),
    pytest.param(
        "  " + "a" * user_constants.NAME_MAX_LENGTH + "  ",
        "A" + "a" * (user_constants.NAME_MAX_LENGTH - 1),
        id="max-length-after-trimming",
    ),
    pytest.param(
        "a" * 15 + "   " + "b" * 14,
        "A" + "a" * 14 + " " + "B" + "b" * 13,
        id="max-length-after-collapsing-spaces",
    ),
]

INVALID_LENGTH_NAMES = [
    pytest.param("U", id="below-min-length"),
    pytest.param(" U ", id="below-min-length-after-trimming"),
    pytest.param("1", id="below-min-length-with-invalid-character"),
    pytest.param("a" * (user_constants.NAME_MAX_LENGTH + 1), id="above-max-length"),
    pytest.param("a" * 15 + " " + "b" * 15, id="above-max-length-with-space"),
    pytest.param(
        "1" * (user_constants.NAME_MAX_LENGTH + 1),
        id="above-max-length-with-invalid-characters",
    ),
]

INVALID_CHARACTER_NAMES = [
    pytest.param("Umar Ali Name Extra", id="four-words"),
    pytest.param("U Mar", id="single-letter-first-word"),
    pytest.param("Um m", id="single-letter-last-word"),
    pytest.param("Umar -Ali", id="space-before-hyphen"),
    pytest.param("Umar- Ali", id="space-after-hyphen"),
    pytest.param("-Umarali", id="leading-hyphen"),
    pytest.param("Umarali-", id="trailing-hyphen"),
    pytest.param("'Umarali", id="leading-apostrophe"),
    pytest.param("Umarali'", id="trailing-apostrophe"),
    pytest.param("Umar--Ali", id="double-hyphen"),
    pytest.param("Umar''Ali", id="double-apostrophe"),
    pytest.param("Um-ar-Ali", id="two-hyphens-in-word"),
    pytest.param("U'mar'Ali", id="two-apostrophes-in-word"),
    pytest.param("U'mar-Ali", id="apostrophe-and-hyphen-in-word"),
    pytest.param("Umar—Ali", id="em-dash"),
    pytest.param("Umar’Ali", id="curly-apostrophe"),
    pytest.param("123Umarali", id="leading-digits"),
    pytest.param("Umarali123", id="trailing-digits"),
    pytest.param("Умарали", id="cyrillic-letters"),
    pytest.param("Ùmäřáľ", id="accented-letters"),
]

FORBIDDEN_SYMBOLS = [
    pytest.param("~", id="tilde"),
    pytest.param("!", id="exclamation-mark"),
    pytest.param("@", id="at-sign"),
    pytest.param("#", id="hash"),
    pytest.param("$", id="dollar"),
    pytest.param("%", id="percent"),
    pytest.param("^", id="caret"),
    pytest.param("&", id="ampersand"),
    pytest.param("*", id="asterisk"),
    pytest.param("(", id="opening-parenthesis"),
    pytest.param(")", id="closing-parenthesis"),
    pytest.param("_", id="underscore"),
    pytest.param("+", id="plus"),
    pytest.param("{", id="opening-brace"),
    pytest.param("}", id="closing-brace"),
    pytest.param("[", id="opening-bracket"),
    pytest.param("]", id="closing-bracket"),
    pytest.param(";", id="semicolon"),
    pytest.param("/", id="slash"),
    pytest.param(",", id="comma"),
    pytest.param(".", id="period"),
    pytest.param("<", id="less-than"),
    pytest.param(">", id="greater-than"),
]


class TestValidateNameAccepted:
    @pytest.mark.parametrize(("raw_name", "expected_name"), ACCEPTED_NAMES)
    def test_validate_name_valid_input_returns_formatted_name(
        self, raw_name: str, expected_name: str
    ) -> None:
        assert validate_name(raw_name, "first_name") == expected_name

    @pytest.mark.parametrize(("raw_name", "expected_name"), LENGTH_BOUNDARY_NAMES)
    def test_validate_name_length_at_limit_returns_formatted_name(
        self, raw_name: str, expected_name: str
    ) -> None:
        assert validate_name(raw_name, "first_name") == expected_name


class TestValidateNameRejected:
    @pytest.mark.parametrize("raw_name", INVALID_LENGTH_NAMES)
    def test_validate_name_invalid_length_raises_length_error(
        self, raw_name: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_name(raw_name, "first_name")

        assert error_info.value.type == "invalid_first_name_length"

    @pytest.mark.parametrize("raw_name", INVALID_CHARACTER_NAMES)
    def test_validate_name_invalid_format_raises_characters_error(
        self, raw_name: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_name(raw_name, "first_name")

        assert error_info.value.type == "invalid_first_name_characters"

    @pytest.mark.parametrize("symbol", FORBIDDEN_SYMBOLS)
    def test_validate_name_forbidden_symbol_raises_characters_error(
        self, symbol: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_name(f"Umar{symbol}Ali", "first_name")

        assert error_info.value.type == "invalid_first_name_characters"


class TestFieldValidators:
    @pytest.mark.parametrize("field_validator", NAME_VALIDATORS)
    def test_validate_field_valid_name_returns_formatted_name(
        self, field_validator: NameValidator
    ) -> None:
        assert field_validator("  umar-ali ") == "Umar-Ali"

    @pytest.mark.parametrize(("field_validator", "field_name"), FIELD_VALIDATORS)
    def test_validate_field_invalid_name_raises_error_for_own_field(
        self, field_validator: NameValidator, field_name: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            field_validator("Umar123")

        assert error_info.value.type == f"invalid_{field_name}_characters"

    @pytest.mark.parametrize("blank_name", BLANK_NAMES)
    @pytest.mark.parametrize(
        ("field_validator", "field_name"), REQUIRED_FIELD_VALIDATORS
    )
    def test_validate_required_name_blank_raises_length_error(
        self, field_validator: NameValidator, field_name: str, blank_name: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            field_validator(blank_name)

        assert error_info.value.type == f"invalid_{field_name}_length"

    @pytest.mark.parametrize("blank_name", BLANK_NAMES)
    def test_validate_middle_name_blank_returns_none(self, blank_name: str) -> None:
        assert validate_middle_name(blank_name) is None
