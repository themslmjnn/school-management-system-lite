from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Path, Query, Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from school_management_system_lite.core.auth.authentication import (
    CurrentUser,
    authenticate_user,
)
from school_management_system_lite.core.auth.authorization import require_roles
from school_management_system_lite.core.config import Settings, get_settings
from school_management_system_lite.core.pagination.schemas import PaginationParams
from school_management_system_lite.users.utils.enums import UserRole


# DATABASE
async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    session_factory: async_sessionmaker[AsyncSession] = (
        request.app.state.session_factory
    )

    async with session_factory() as db_session:
        yield db_session


DBSessionDep = Annotated[AsyncSession, Depends(get_db_session)]


# REDIS
def get_redis_client(request: Request) -> Redis | None:
    return request.app.state.redis_client


RedisClientDep = Annotated[Redis | None, Depends(get_redis_client)]


# SETTINGS
SettingsDep = Annotated[Settings, Depends(get_settings)]


# AUTHENTICATION
AuthenticatedUserDep = Annotated[CurrentUser, Depends(authenticate_user)]


# AUTHORISATION
SystemAdminDep = Annotated[CurrentUser, Depends(require_roles(UserRole.SYSTEM_ADMIN))]
DirectorDep = Annotated[CurrentUser, Depends(require_roles(UserRole.DIRECTOR))]


# PAGINATION
PaginationDep = Annotated[PaginationParams, Query()]


# PATH PARAMETERS
IntIdPathDep = Annotated[int, Path(ge=1, le=2147483647)]
