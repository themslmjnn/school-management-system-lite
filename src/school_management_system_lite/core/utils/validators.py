import unicodedata

from pydantic_core import PydanticCustomError


def reject_control_characters(value: str, field: str) -> str:
    if any(unicodedata.category(char) == "Cc" for char in value):
        label = field.replace("_", " ").capitalize()

        raise PydanticCustomError(
            f"invalid_{field}_characters",
            f"{label} must not contain control characters",
        )

    return value
