from typing import Annotated

from fastapi import Depends

from school_management_system_lite.core.auth.authentication import (
    CurrentUser,
    authenticate_user,
)
from school_management_system_lite.core.auth.authorization import require_roles
from school_management_system_lite.users.utils.enums import UserRole

# AUTHENTICATION
AuthenticatedUserDep = Annotated[CurrentUser, Depends(authenticate_user)]


# AUTHORISATION
SystemAdminDep = Annotated[CurrentUser, Depends(require_roles(UserRole.SYSTEM_ADMIN))]
DirectorDep = Annotated[CurrentUser, Depends(require_roles(UserRole.DIRECTOR))]
