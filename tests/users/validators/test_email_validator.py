import pytest
from pydantic_core import PydanticCustomError

from school_management_system_lite.users.utils import constants as user_constants
from school_management_system_lite.users.utils.validators import validate_email


def _make_email(length: int) -> str:
    domain = "@x.com"

    return "a" * (length - len(domain)) + domain


MAX_LENGTH_EMAIL = _make_email(user_constants.EMAIL_MAX_LENGTH)

ACCEPTED_LOCAL_PARTS = [
    pytest.param("a@x.com", id="single-letter"),
    pytest.param("a.b.c@x.com", id="single-dots"),
    pytest.param("anna_ivanova@my-school.edu", id="underscore"),
    pytest.param("user123@school.edu", id="letters-and-digits"),
    pytest.param("_a@x.com", id="leading-underscore"),
    pytest.param("a_@x.com", id="trailing-underscore"),
    pytest.param("1@x.com", id="single-digit"),
    pytest.param("anna-maria@x.com", id="single-hyphen"),
    pytest.param("a-b-c@x.com", id="several-hyphens"),
    pytest.param("a.b-c_d@x.com", id="mixed-separators"),
    pytest.param("a__b@x.com", id="double-underscore"),
]

ACCEPTED_DOMAINS = [
    pytest.param("a@sub.domain.example.org", id="subdomains"),
    pytest.param("a@x-y.com", id="hyphen"),
    pytest.param("a@x--y.com", id="double-hyphen"),
    pytest.param("a@1x.com", id="leading-digit"),
    pytest.param("a@123.com", id="all-digit-label"),
    pytest.param("a@a.aa", id="shortest-domain"),
    pytest.param("a@x.museum", id="long-ending"),
]

NORMALIZED_EMAILS = [
    pytest.param("A@X.COM", "a@x.com", id="uppercase"),
    pytest.param("Anna.Ivanova@School.EDU", "anna.ivanova@school.edu", id="mixed-case"),
    pytest.param("  a@x.com  ", "a@x.com", id="surrounding-spaces"),
    pytest.param("\ta@x.com\n", "a@x.com", id="surrounding-tab-and-newline"),
    pytest.param(
        "\u00a0a@x.com\u00a0", "a@x.com", id="surrounding-non-breaking-spaces"
    ),
]

ACCEPTED_MAX_LENGTH_EMAILS = [
    pytest.param(MAX_LENGTH_EMAIL, id="max-length"),
    pytest.param(
        " " * 100 + MAX_LENGTH_EMAIL + " " * 100, id="max-length-after-trimming"
    ),
]

INVALID_STRUCTURE_EMAILS = [
    # empty or incomplete
    pytest.param("", id="empty"),
    pytest.param("   ", id="spaces-only"),
    pytest.param("@", id="at-sign-only"),
    pytest.param("a", id="missing-at-sign"),
    pytest.param("a@", id="missing-domain"),
    pytest.param("@x.com", id="missing-local-part"),
    # number of at signs
    pytest.param("a@@x.com", id="double-at-sign"),
    pytest.param("a@b@x.com", id="two-at-signs"),
    # whitespace inside
    pytest.param("a b@x.com", id="space-in-local-part"),
    pytest.param("a@x .com", id="space-before-dot"),
    pytest.param("a@x.c om", id="space-in-ending"),
    pytest.param("a@x.com b", id="text-after-space"),
    pytest.param("a\n@x.com", id="newline-before-at-sign"),
]

INVALID_LOCAL_PARTS = [
    # misplaced dots
    pytest.param(".a@x.com", id="leading-dot"),
    pytest.param("a.@x.com", id="trailing-dot"),
    pytest.param(".@x.com", id="dot-only"),
    pytest.param("a..b@x.com", id="double-dot"),
    # misplaced hyphens
    pytest.param("-a@x.com", id="leading-hyphen"),
    pytest.param("a-@x.com", id="trailing-hyphen"),
    pytest.param("-@x.com", id="hyphen-only"),
    pytest.param("a--b@x.com", id="double-hyphen"),
    pytest.param("a.-b@x.com", id="dot-then-hyphen"),
    pytest.param("a-.b@x.com", id="hyphen-then-dot"),
    # forbidden symbols
    pytest.param("user+tag@x.com", id="plus"),
    pytest.param("a,b@x.com", id="comma"),
    pytest.param("a!b@x.com", id="exclamation-mark"),
    pytest.param("a'b@x.com", id="apostrophe"),
    pytest.param("a:b@x.com", id="colon"),
    pytest.param('"a"@x.com', id="double-quotes"),
    pytest.param("a\x00@x.com", id="null-character"),
]

INVALID_DOMAINS = [
    # structure
    pytest.param("a@x", id="missing-dot"),
    pytest.param("a@.com", id="missing-name"),
    pytest.param("a@x.", id="missing-ending"),
    pytest.param("a@.x.com", id="leading-dot"),
    pytest.param("a@x.com.", id="trailing-dot"),
    pytest.param("a@x..com", id="double-dot"),
    # hyphens
    pytest.param("a@-x.com", id="leading-hyphen"),
    pytest.param("a@x-.com", id="trailing-hyphen"),
    pytest.param("a@x.-com", id="hyphen-before-ending"),
    # ending
    pytest.param("a@x.c", id="one-letter-ending"),
    pytest.param("a@x.c1", id="digit-in-ending"),
    pytest.param("a@x.123", id="numeric-ending"),
    pytest.param("a@x.c-m", id="hyphen-in-ending"),
    pytest.param("a@x.xn--p1ai", id="punycode-ending"),
    pytest.param("a@1.2.3.4", id="ip-address"),
    # forbidden symbols
    pytest.param("a@_x.com", id="leading-underscore"),
    pytest.param("a@x_y.com", id="underscore"),
    pytest.param("a@x.com/path", id="slash"),
    pytest.param("a@x.com,", id="trailing-comma"),
]

NON_ASCII_EMAILS = [
    pytest.param("анна@x.com", id="cyrillic-local-part"),
    pytest.param("a@школа.рф", id="cyrillic-domain"),
    pytest.param("josé@x.com", id="accented-local-part"),
    pytest.param("a@x.cöm", id="accented-domain"),
    pytest.param("a\u00a0@x.com", id="non-breaking-space"),
    pytest.param("a\u200b@x.com", id="zero-width-space"),
    pytest.param("\u212aarl@x.com", id="kelvin-sign-local-part"),
    pytest.param("a@\u212aschool.com", id="kelvin-sign-domain"),
]


class TestValidateEmailAccepted:
    @pytest.mark.parametrize("email", ACCEPTED_LOCAL_PARTS)
    def test_validate_email_valid_local_part_returns_email(self, email: str) -> None:
        assert validate_email(email) == email

    @pytest.mark.parametrize("email", ACCEPTED_DOMAINS)
    def test_validate_email_valid_domain_returns_email(self, email: str) -> None:
        assert validate_email(email) == email

    @pytest.mark.parametrize(("raw_email", "expected_email"), NORMALIZED_EMAILS)
    def test_validate_email_unnormalized_input_returns_normalized_email(
        self, raw_email: str, expected_email: str
    ) -> None:
        assert validate_email(raw_email) == expected_email

    @pytest.mark.parametrize("raw_email", ACCEPTED_MAX_LENGTH_EMAILS)
    def test_validate_email_length_at_limit_returns_email(self, raw_email: str) -> None:
        assert validate_email(raw_email) == MAX_LENGTH_EMAIL


class TestValidateEmailRejected:
    @pytest.mark.parametrize("raw_email", INVALID_STRUCTURE_EMAILS)
    def test_validate_email_invalid_structure_raises_error(
        self, raw_email: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_email(raw_email)

        assert error_info.value.type == "invalid_email"

    @pytest.mark.parametrize("raw_email", INVALID_LOCAL_PARTS)
    def test_validate_email_invalid_local_part_raises_error(
        self, raw_email: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_email(raw_email)

        assert error_info.value.type == "invalid_email"

    @pytest.mark.parametrize("raw_email", INVALID_DOMAINS)
    def test_validate_email_invalid_domain_raises_error(self, raw_email: str) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_email(raw_email)

        assert error_info.value.type == "invalid_email"

    @pytest.mark.parametrize("raw_email", NON_ASCII_EMAILS)
    def test_validate_email_non_ascii_character_raises_error(
        self, raw_email: str
    ) -> None:
        with pytest.raises(PydanticCustomError) as error_info:
            validate_email(raw_email)

        assert error_info.value.type == "invalid_email"

    def test_validate_email_length_above_limit_raises_error(self) -> None:
        too_long_email = _make_email(user_constants.EMAIL_MAX_LENGTH + 1)

        with pytest.raises(PydanticCustomError) as error_info:
            validate_email(too_long_email)

        assert error_info.value.type == "invalid_email"
