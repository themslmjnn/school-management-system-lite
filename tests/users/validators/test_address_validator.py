import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils.validators import validate_address

MIN_LENGTH = user_constants.ADDRESS_MIN_LENGTH
MAX_LENGTH = user_constants.ADDRESS_MAX_LENGTH
HALF_LENGTH = MAX_LENGTH // 2

LENGTH_ERROR = "invalid_address_length"
CHARACTERS_ERROR = "invalid_address_characters"
TOO_SHORT_MESSAGE = f"Address must be at least {MIN_LENGTH} characters"
TOO_LONG_MESSAGE = f"Address must be at most {MAX_LENGTH} characters"

BASE_ADDRESS = "Main Street 12, Tashkent"

UNCHANGED_ADDRESSES = [
    pytest.param(BASE_ADDRESS, id="plain"),
    pytest.param("Tashkent, Chilanzar 7, apt. 12/3", id="slash-and-period"),
    pytest.param("12 Main St., Apt #4-B", id="hash-and-hyphen"),
    pytest.param("P.O. Box 123 (north)", id="parentheses"),
    pytest.param("Ташкент, ул. Навои, д. 5", id="cyrillic"),
    pytest.param("Rue de l'Église 3, Zürich", id="accented-letters"),
    pytest.param("东京都 新宿区 1-1 丁目 2-3", id="chinese-characters"),
    pytest.param("main STREET 12, tashkent", id="letter-case-kept"),
    # known limitation: invisible formatting characters are accepted
    pytest.param("Main\u200bStreet 12, Tashkent", id="zero-width-space-accepted"),
    pytest.param("a" * MIN_LENGTH, id="min-length"),
    pytest.param("a" * MAX_LENGTH, id="max-length"),
    pytest.param("ж" * MAX_LENGTH, id="max-length-non-english"),
]

NORMALIZED_ADDRESSES = [
    pytest.param("  Main   Street   12,   Tashkent  ", BASE_ADDRESS, id="extra-spaces"),
    pytest.param("Main\tStreet\n12, Tashkent", BASE_ADDRESS, id="tab-and-newline"),
    pytest.param(
        "Main\u00a0Street 12, Tashkent", BASE_ADDRESS, id="non-breaking-space"
    ),
    pytest.param(
        "Main\x1cStreet 12, Tashkent", BASE_ADDRESS, id="whitespace-control-character"
    ),
    pytest.param(
        "  " + "a" * MAX_LENGTH + "  ",
        "a" * MAX_LENGTH,
        id="max-length-after-trimming",
    ),
    pytest.param(
        "a" * HALF_LENGTH + " " * 40 + "b" * (MAX_LENGTH - HALF_LENGTH - 1),
        "a" * HALF_LENGTH + " " + "b" * (MAX_LENGTH - HALF_LENGTH - 1),
        id="max-length-after-collapsing",
    ),
]

BLANK_ADDRESSES = [
    pytest.param("", id="empty"),
    pytest.param("     ", id="spaces-only"),
    pytest.param(" \t \n ", id="mixed-whitespace"),
    pytest.param("\u00a0", id="non-breaking-space"),
    pytest.param("\x1c", id="whitespace-control-character"),
]

INVALID_LENGTH_ADDRESSES = [
    pytest.param("a" * (MIN_LENGTH - 1), TOO_SHORT_MESSAGE, id="below-min-length"),
    pytest.param(
        "a" * 7 + " " * 50 + "b" * 6,
        TOO_SHORT_MESSAGE,
        id="below-min-length-after-collapsing",
    ),
    pytest.param("a" * (MAX_LENGTH + 1), TOO_LONG_MESSAGE, id="above-max-length"),
    pytest.param(
        "a" * HALF_LENGTH + " " + "b" * HALF_LENGTH,
        TOO_LONG_MESSAGE,
        id="above-max-length-with-space",
    ),
    pytest.param("\x00", TOO_SHORT_MESSAGE, id="below-min-length-control-character"),
]

CONTROL_CHARACTER_ADDRESSES = [
    pytest.param(BASE_ADDRESS + "\x00", id="trailing-null"),
    pytest.param("\x00" + BASE_ADDRESS, id="leading-null"),
    pytest.param("Main\x00Street 12, Tashkent", id="inner-null"),
    pytest.param(BASE_ADDRESS + "\x07", id="bell"),
    pytest.param(BASE_ADDRESS + "\x1b", id="escape"),
    pytest.param(BASE_ADDRESS + "\x7f", id="delete"),
    pytest.param(BASE_ADDRESS + "\x9f", id="c1-control"),
    pytest.param("\x00" * MIN_LENGTH, id="only-null-characters"),
]


class TestValidateAddressAccepted:
    @pytest.mark.parametrize("address", UNCHANGED_ADDRESSES)
    def test_validate_address_valid_input_returns_address_unchanged(
        self, address: str
    ) -> None:
        assert validate_address(address) == address

    @pytest.mark.parametrize(("raw_address", "expected_address"), NORMALIZED_ADDRESSES)
    def test_validate_address_extra_whitespace_returns_normalized_address(
        self, raw_address: str, expected_address: str
    ) -> None:
        assert validate_address(raw_address) == expected_address


class TestValidateAddressBlank:
    @pytest.mark.parametrize("raw_address", BLANK_ADDRESSES)
    def test_validate_address_blank_input_returns_none(self, raw_address: str) -> None:
        assert validate_address(raw_address) is None


class TestValidateAddressRejected:
    @pytest.mark.parametrize(
        ("raw_address", "expected_message"), INVALID_LENGTH_ADDRESSES
    )
    def test_validate_address_invalid_length_raises_length_error(
        self, raw_address: str, expected_message: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_address(raw_address)

        assert error_info.value.type == LENGTH_ERROR
        assert error_info.value.message() == expected_message

    @pytest.mark.parametrize("raw_address", CONTROL_CHARACTER_ADDRESSES)
    def test_validate_address_control_character_raises_characters_error(
        self, raw_address: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_address(raw_address)

        assert error_info.value.type == CHARACTERS_ERROR
