from collections.abc import Callable
from typing import Annotated

from fastapi import Depends

from school_management_system_lite.core.auth.authentication import (
    AuthenticatedUserDep,
    CurrentUser,
)
from school_management_system_lite.core.exceptions.exceptions import AccessDeniedError
from school_management_system_lite.users.utils.enums import UserRole


def require_roles(*roles: UserRole) -> Callable[..., CurrentUser]:
    def guard(authenticated_user: AuthenticatedUserDep) -> CurrentUser:
        if authenticated_user.role not in roles:
            raise AccessDeniedError()

        return authenticated_user

    return guard


SystemAdminDep = Annotated[CurrentUser, Depends(require_roles(UserRole.SYSTEM_ADMIN))]
DirectorDep = Annotated[CurrentUser, Depends(require_roles(UserRole.DIRECTOR))]
