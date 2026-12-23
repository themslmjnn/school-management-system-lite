from sqlalchemy.exc import IntegrityError


def get_integrity_error_constraint_name(exc: IntegrityError) -> str | None:
    return getattr(
        getattr(exc.orig, "__cause__", None),
        "constraint_name",
        None,
    )
