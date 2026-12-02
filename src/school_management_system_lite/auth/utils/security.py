import hashlib
import secrets

import bcrypt
from fastapi.concurrency import run_in_threadpool

from school_management_system_lite.auth.utils.constants import PASSWORD_MAX_BYTES

_DUMMY_HASH = bcrypt.hashpw(
    secrets.token_urlsafe(16).encode(), bcrypt.gensalt()
).decode()


def sha256(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _hash_password_sync(password: str) -> str:
    encoded_password = password.encode()
    if len(encoded_password) > PASSWORD_MAX_BYTES:
        raise ValueError(f"Password must be at most {PASSWORD_MAX_BYTES} bytes")

    return bcrypt.hashpw(encoded_password, bcrypt.gensalt()).decode()


def _verify_password_sync(plain_password: str, hashed_password: str | None) -> bool:
    encoded_plain_password = plain_password.encode()
    is_plain_password_too_long = len(encoded_plain_password) > PASSWORD_MAX_BYTES
    target_hashed_password = hashed_password or _DUMMY_HASH

    try:
        are_passwords_matched = bcrypt.checkpw(
            encoded_plain_password[:PASSWORD_MAX_BYTES], target_hashed_password.encode()
        )

    except ValueError:
        return False

    return (
        are_passwords_matched
        and not is_plain_password_too_long
        and hashed_password is not None
    )


async def hash_password(password: str) -> str:
    return await run_in_threadpool(_hash_password_sync, password)


async def verify_password(plain_password: str, hashed_password: str | None) -> bool:
    return await run_in_threadpool(
        _verify_password_sync, plain_password, hashed_password
    )
