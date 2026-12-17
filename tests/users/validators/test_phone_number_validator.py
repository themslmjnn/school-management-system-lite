import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils.validators import validate_phone_number


def _make_phone(digit_count: int, separator: str = "") -> str:
    digits = ("1234567890" * 2)[:digit_count]
    return "+" + separator.join(digits)


ACCEPTED_FORMATS = [
    pytest.param("+998901234567", "+998901234567", id="no-spaces"),
    pytest.param("+998 90 123 45 67", "+998901234567", id="single-spaces"),
    pytest.param("  +7 999 123 45 67 ", "+79991234567", id="surrounding-spaces"),
    pytest.param(
        "\t+998901234567\n", "+998901234567", id="surrounding-tab-and-newline"
    ),
    pytest.param(
        "\u00a0+998901234567\u00a0",
        "+998901234567",
        id="surrounding-non-breaking-spaces",
    ),
    pytest.param("+992 00 123 4567", "+992001234567", id="group-starting-with-zero"),
]

ACCEPTED_DIGIT_LIMITS = [
    pytest.param(
        _make_phone(user_constants.PHONE_MIN_DIGITS),
        _make_phone(user_constants.PHONE_MIN_DIGITS),
        id="min-digits",
    ),
    pytest.param(
        _make_phone(user_constants.PHONE_MAX_DIGITS),
        _make_phone(user_constants.PHONE_MAX_DIGITS),
        id="max-digits",
    ),
    pytest.param(
        _make_phone(user_constants.PHONE_MAX_DIGITS, separator=" "),
        _make_phone(user_constants.PHONE_MAX_DIGITS),
        id="max-digits-with-spaces",
    ),
]

OUT_OF_RANGE_PHONES = [
    pytest.param(
        _make_phone(user_constants.PHONE_MIN_DIGITS - 1), id="below-min-digits"
    ),
    pytest.param(
        _make_phone(user_constants.PHONE_MIN_DIGITS - 1, separator=" "),
        id="below-min-digits-with-spaces",
    ),
    pytest.param(
        _make_phone(user_constants.PHONE_MAX_DIGITS + 1), id="above-max-digits"
    ),
    pytest.param(
        _make_phone(user_constants.PHONE_MAX_DIGITS + 1, separator=" "),
        id="above-max-digits-with-spaces",
    ),
]

INVALID_FORMAT_PHONES = [
    # empty or missing parts
    pytest.param("", id="empty"),
    pytest.param("   ", id="spaces-only"),
    pytest.param("+", id="plus-only"),
    # plus sign
    pytest.param("998901234567", id="missing-plus"),
    pytest.param("++998901234567", id="double-plus"),
    pytest.param("+998+901234567", id="plus-inside-number"),
    pytest.param("tel:+99890123", id="text-before-plus"),
    # leading zero
    pytest.param("+0123456789", id="leading-zero"),
    # spaces and other whitespace
    pytest.param("+ 998901234567", id="space-after-plus"),
    pytest.param("+998  90 123 45 67", id="double-space"),
    pytest.param("+998\t90123456", id="tab-inside-number"),
    pytest.param("+998\n90123456", id="newline-inside-number"),
    pytest.param("+998\u00a090123456", id="non-breaking-space-inside-number"),
    # symbols and letters
    pytest.param("+998-90-123-4567", id="hyphens"),
    pytest.param("+998.90.123.4567", id="periods"),
    pytest.param("+998(90)1234567", id="parentheses"),
    pytest.param("+998_901234567", id="underscore"),
    pytest.param("+998,901234567", id="comma"),
    pytest.param("+998a901234567", id="letter-inside-number"),
    pytest.param("+998901234567a", id="trailing-letter"),
    # non-ASCII digits
    pytest.param("+99890123456\u0663", id="arabic-indic-digit"),
    pytest.param(
        "+\uff11\uff12\uff13\uff14\uff15\uff16\uff17\uff18", id="fullwidth-digits"
    ),
    pytest.param("+99890123456\u00b2", id="superscript-digit"),
]


class TestValidatePhoneNumberAccepted:
    @pytest.mark.parametrize(("raw_phone", "expected_phone"), ACCEPTED_FORMATS)
    def test_validate_phone_number_valid_format_returns_normalized_number(
        self, raw_phone: str, expected_phone: str
    ) -> None:
        assert validate_phone_number(raw_phone) == expected_phone

    @pytest.mark.parametrize(("raw_phone", "expected_phone"), ACCEPTED_DIGIT_LIMITS)
    def test_validate_phone_number_digit_count_at_limit_returns_normalized_number(
        self, raw_phone: str, expected_phone: str
    ) -> None:
        assert validate_phone_number(raw_phone) == expected_phone


class TestValidatePhoneNumberRejected:
    @pytest.mark.parametrize("raw_phone", OUT_OF_RANGE_PHONES)
    def test_validate_phone_number_digit_count_out_of_range_raises_error(
        self, raw_phone: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_phone_number(raw_phone)

        assert error_info.value.type == "invalid_phone_number"

    @pytest.mark.parametrize("raw_phone", INVALID_FORMAT_PHONES)
    def test_validate_phone_number_invalid_format_raises_error(
        self, raw_phone: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_phone_number(raw_phone)

        assert error_info.value.type == "invalid_phone_number"
