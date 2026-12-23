from collections.abc import Sequence

from fastapi import APIRouter, Request, Response, status

from school_management_system_lite.academics.student_group_assignments import (
    services as academics_service,
)
from school_management_system_lite.core.auth.authorization import SystemAdminDep
from school_management_system_lite.core.dependencies import DBSessionDep, IntIdPathDep
from school_management_system_lite.core.limiter import get_user_identifier, limiter
from school_management_system_lite.users.schemas.system_admin import (
    StudentResponseAdminBase,
)

router = APIRouter(
    tags=["Academics Module | Student Group Assignments - System Admin & Director"]
)


@router.post(
    "/admin/groups/{group_id}/students/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def assign_student_to_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    group_id: IntIdPathDep,
):
    await academics_service.assign_student_to_group(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        group_id=group_id,
    )


@router.patch(
    "/admin/groups/{group_id}/students/{student_id}/unassign",
    status_code=status.HTTP_204_NO_CONTENT,
)
@limiter.limit("7/minute", key_func=get_user_identifier)
async def unassign_student_from_group(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    authenticated_user: SystemAdminDep,
    user_id: IntIdPathDep,
    group_id: IntIdPathDep,
):
    await academics_service.unassign_student_from_group(
        db_session,
        actor_id=authenticated_user.user_id,
        target_user_id=user_id,
        group_id=group_id,
    )


@router.get(
    "/admin/groups/{group_id}/students",
    response_model=Sequence[StudentResponseAdminBase],
    status_code=status.HTTP_200_OK,
)
@limiter.limit("15/minute")
async def list_group_students(
    request: Request,
    response: Response,
    db_session: DBSessionDep,
    _authenticated_user: SystemAdminDep,
    group_id: IntIdPathDep,
):
    return await academics_service.list_group_students(db_session, group_id)
