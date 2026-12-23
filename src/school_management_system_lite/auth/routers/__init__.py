from fastapi import APIRouter

from school_management_system_lite.auth.routers.authenticated import (
    router as authenticated_router,
)
from school_management_system_lite.auth.routers.public import router as public_router
from school_management_system_lite.auth.routers.system_admin import (
    router as system_admin_router,
)

router = APIRouter()

router.include_router(system_admin_router)
router.include_router(public_router)
router.include_router(authenticated_router)
