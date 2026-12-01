from datetime import UTC, date, datetime

from sqlalchemy.exc import IntegrityError


def calculate_age(birth_date: date, today: date | None = None) -> int:
    today = today or datetime.now(UTC).date()

    return (
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day))
    )


def get_integrity_error_constraint_name(exc: IntegrityError) -> str | None:
    return getattr(
        getattr(exc.orig, "__cause__", None),
        "constraint_name",
        None,
    )
