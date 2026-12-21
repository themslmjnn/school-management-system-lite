import string

from pydantic_core import PydanticCustomError

from school_management_system_lite.auth.utils.constants import (
    PASSWORD_MAX_BYTES,
    PASSWORD_MIN_LENGTH,
)

_ASCII_ALPHANUMERIC = frozenset(string.ascii_letters + string.digits)


def validate_password(password: str) -> str:
    if len(password) < PASSWORD_MIN_LENGTH:
        raise PydanticCustomError(
            "invalid_password_length",
            f"Password must be at least {PASSWORD_MIN_LENGTH} characters",
        )

    if len(password.encode()) > PASSWORD_MAX_BYTES:
        raise PydanticCustomError(
            "invalid_password_length",
            f"Password must be at most {PASSWORD_MAX_BYTES} bytes. "
            "Non-English characters take more than one byte",
        )

    if not any(char in string.ascii_uppercase for char in password):
        raise PydanticCustomError(
            "password_no_uppercase",
            "Password must contain at least one uppercase English letter",
        )

    if not any(char in string.ascii_lowercase for char in password):
        raise PydanticCustomError(
            "password_no_lowercase",
            "Password must contain at least one lowercase English letter",
        )

    if not any(char in string.digits for char in password):
        raise PydanticCustomError(
            "password_no_digit",
            "Password must contain at least one digit (0-9)",
        )

    if not any(char not in _ASCII_ALPHANUMERIC for char in password):
        raise PydanticCustomError(
            "password_no_special_character",
            "Password must contain at least one special character "
            "(any character that is not an English letter or a digit)",
        )

    return password
