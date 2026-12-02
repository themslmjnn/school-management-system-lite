from fastapi import APIRouter

from school_management_system_lite.auth.routers import public as public_router
from school_management_system_lite.auth.routers import (
    system_admin as system_admin_router,
)

router = APIRouter()

router.include_router(system_admin_router)
router.include_router(public_router)
