from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.academics.student_lifecycle import (
    services as academics_service,
)
from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import DBSessionDep, IntIdPathDep
from school_management_system_lite.core.limiter import get_user_identifier, limiter

router = APIRouter(tags=["Academics Module | Student Lifecycle - System Admin"])


@router.patch(
    "/admin/users/students/{user_id}/graduate",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def graduate_student(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    await academics_service.graduate_student(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
    )


@router.patch(
    "/admin/users/students/{user_id}/withdraw",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def withdraw_student(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    await academics_service.withdraw_student(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
    )


@router.patch(
    "/admin/users/students/{user_id}/expel",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("5/minute", key_func=get_user_identifier)
async def expel_student(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
):
    await academics_service.expel_student(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
    )
