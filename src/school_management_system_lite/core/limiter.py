from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from school_management_system_lite.core.config import get_settings


def get_user_identifier(request: Request) -> str:
    user_id = getattr(request.state, "user_id", None)

    if user_id is None:
        return get_remote_address(request)

    return f"users:{user_id}"


limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=get_settings().LIMITER_STORAGE_URI,
    headers_enabled=True,
    key_style="endpoint",
    in_memory_fallback_enabled=True,
    swallow_errors=True,
)
